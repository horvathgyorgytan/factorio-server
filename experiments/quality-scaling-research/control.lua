local shared = require("shared")

--------------------------------------------------------------------------------
-- Lookup tables (rebuilt on load, never stored -- they are pure constants)
--------------------------------------------------------------------------------

-- any module name (real or hidden variant) -> the real module it stands for
local BASE_OF = {}
-- real module name -> { [level] = hidden variant name }
local VARIANTS = {}

for _, base_name in pairs(shared.BASE_MODULES) do
  BASE_OF[base_name] = base_name
  VARIANTS[base_name] = {}
  for level = 1, shared.MAX_LEVEL do
    local variant = shared.variant_name(base_name, level)
    BASE_OF[variant] = base_name
    VARIANTS[base_name][level] = variant
  end
end

-- Entity types that hold modules and therefore need upgrading.
local MODULE_HOLDER = {
  ["assembling-machine"] = true,
  ["furnace"] = true,
  ["rocket-silo"] = true,
  ["mining-drill"] = true,
  ["lab"] = true,
  ["beacon"] = true,
}
if script.active_mods["space-age"] then
  MODULE_HOLDER["agricultural-tower"] = true
end

-- Entity types that can end up holding a hidden variant as a loose item (a bot
-- deconstructs a machine, the modules land in a chest). Those get converted
-- back to the real module so they stack, craft and blueprint normally.
local STORAGE_HOLDER = {
  ["container"] = true,
  ["logistic-container"] = true,
  ["linked-container"] = true,
  ["cargo-wagon"] = true,
  ["car"] = true,
  ["spider-vehicle"] = true,
}

local SWEEP_TYPES = {}
for t in pairs(MODULE_HOLDER) do SWEEP_TYPES[#SWEEP_TYPES + 1] = t end
for t in pairs(STORAGE_HOLDER) do SWEEP_TYPES[#SWEEP_TYPES + 1] = t end

local STORAGE_INVENTORIES = {
  defines.inventory.chest,
  defines.inventory.cargo_wagon,
  defines.inventory.car_trunk,
  defines.inventory.spider_trunk,
}

local BATCH = 400

--------------------------------------------------------------------------------
-- Core swap logic
--------------------------------------------------------------------------------

-- Highest consecutive researched level for a force. The techs are chained, so
-- the first unresearched one ends the ladder.
local function force_level(force)
  local level = 0
  for i = 1, shared.MAX_LEVEL do
    local tech = force.technologies[shared.TECH_PREFIX .. i]
    if tech and tech.researched then level = i else break end
  end
  return level
end

local function wanted_name(base_name, level)
  if level <= 0 then return base_name end
  return VARIANTS[base_name][level]
end

-- Replace a stack in place, preserving count and quality. Quality matters a
-- lot here: a legendary quality module 3 must stay legendary, since the quality
-- tier multiplies the module's effect on top of our research bonus.
local function retarget(stack, target_name)
  stack.set_stack({name = target_name, count = stack.count, quality = stack.quality})
end

local function fix_module_inventory(entity, level)
  local inv = entity.get_module_inventory()
  if not inv or inv.is_empty() then return end
  for i = 1, #inv do
    local stack = inv[i]
    if stack.valid_for_read then
      local base_name = BASE_OF[stack.name]
      if base_name then
        local want = wanted_name(base_name, level)
        if stack.name ~= want then retarget(stack, want) end
      end
    end
  end
end

-- Loose items go back to the plain module. Hidden variants outside a machine
-- would not stack with real ones and could not be used as a crafting ingredient.
local function normalize_inventory(inv)
  if not inv or not inv.valid or inv.is_empty() then return end
  for i = 1, #inv do
    local stack = inv[i]
    if stack.valid_for_read then
      local base_name = BASE_OF[stack.name]
      if base_name and stack.name ~= base_name then retarget(stack, base_name) end
    end
  end
end

local function handle_entity(entity, level_cache)
  if not entity.valid then return end
  if MODULE_HOLDER[entity.type] then
    local force = entity.force
    local level = level_cache[force.index]
    if level == nil then
      level = force_level(force)
      level_cache[force.index] = level
    end
    fix_module_inventory(entity, level)
  elseif STORAGE_HOLDER[entity.type] then
    for _, define in pairs(STORAGE_INVENTORIES) do
      local inv = entity.get_inventory(define)
      if inv then normalize_inventory(inv) end
    end
  end
end

local function fix_single(entity)
  if entity and entity.valid then handle_entity(entity, {}) end
end

--------------------------------------------------------------------------------
-- Rolling sweep
--------------------------------------------------------------------------------
-- There is no event for "a module was inserted into a machine" (bots and other
-- mods do it silently), so a background sweep is the safety net. It walks one
-- surface at a time in batches, and the queue lives in `storage` -- keeping it
-- in a local would desync a client that joined mid-sweep.

local function start_sweep()
  local surfaces = {}
  for _, surface in pairs(game.surfaces) do
    surfaces[#surfaces + 1] = surface.index
  end
  storage.sweep = {surfaces = surfaces, next_surface = 1, queue = nil, cursor = 1}
end

local function process_sweep()
  local sweep = storage.sweep
  if not sweep then return end

  if not sweep.queue then
    local index = sweep.surfaces[sweep.next_surface]
    if not index then
      storage.sweep = nil
      return
    end
    sweep.next_surface = sweep.next_surface + 1
    local surface = game.get_surface(index)
    if surface then
      sweep.queue = surface.find_entities_filtered({type = SWEEP_TYPES})
      sweep.cursor = 1
    end
    return
  end

  local level_cache = {}
  local done = 0
  while sweep.cursor <= #sweep.queue and done < BATCH do
    handle_entity(sweep.queue[sweep.cursor], level_cache)
    sweep.cursor = sweep.cursor + 1
    done = done + 1
  end

  if sweep.cursor > #sweep.queue then sweep.queue = nil end
end

--------------------------------------------------------------------------------
-- Blueprints
--------------------------------------------------------------------------------
-- A blueprint taken off an upgraded machine would record the hidden variant,
-- and the resulting ghost would ask bots for an item that has no recipe --
-- unbuildable forever. Rewrite those module requests back to the real module.

local function sanitize_blueprint(stack)
  if not (stack and stack.valid and stack.valid_for_read) then return end
  if not stack.is_blueprint then return end

  local entities = stack.get_blueprint_entities()
  if not entities then return end

  local changed = false
  for _, entity in pairs(entities) do
    if entity.items then
      for key, plan in pairs(entity.items) do
        if type(plan) == "table" and plan.id and plan.id.name then
          -- 2.0 format: array of BlueprintInsertPlan
          local base_name = BASE_OF[plan.id.name]
          if base_name and plan.id.name ~= base_name then
            plan.id.name = base_name
            changed = true
          end
        elseif type(key) == "string" then
          -- Defensive: older name -> count map
          local base_name = BASE_OF[key]
          if base_name and key ~= base_name then
            entity.items[base_name] = (entity.items[base_name] or 0) + plan
            entity.items[key] = nil
            changed = true
          end
        end
      end
    end
  end

  if changed then stack.set_blueprint_entities(entities) end
end

local function blueprint_from_event(event)
  local player = game.get_player(event.player_index)
  if not player then return end
  if event.stack and event.stack.valid_for_read then return event.stack end
  local setup = player.blueprint_to_setup
  if setup and setup.valid_for_read then return setup end
  local cursor = player.cursor_stack
  if cursor and cursor.valid_for_read and cursor.is_blueprint then return cursor end
end

--------------------------------------------------------------------------------
-- Events
--------------------------------------------------------------------------------

script.on_init(start_sweep)
script.on_configuration_changed(start_sweep)

script.on_event(defines.events.on_research_finished, function(event)
  if string.sub(event.research.name, 1, #shared.TECH_PREFIX) == shared.TECH_PREFIX then
    start_sweep()
  end
end)

-- Un-researching does not raise on_research_finished, so the downgrade needs
-- its own hook -- otherwise machines keep the stronger modules until the next
-- periodic sweep.
script.on_event(defines.events.on_research_reversed, function(event)
  if string.sub(event.research.name, 1, #shared.TECH_PREFIX) == shared.TECH_PREFIX then
    start_sweep()
  end
end)

-- Console research resets, /editor, other mods handing out technologies.
script.on_event(defines.events.on_technology_effects_reset, start_sweep)
script.on_event(defines.events.on_force_created, start_sweep)

local build_events = {
  defines.events.on_built_entity,
  defines.events.on_robot_built_entity,
  defines.events.on_space_platform_built_entity,
  defines.events.script_raised_built,
  defines.events.script_raised_revive,
  defines.events.on_entity_cloned,
}
for _, event_id in pairs(build_events) do
  if event_id then
    script.on_event(event_id, function(event)
      fix_single(event.entity or event.destination)
    end)
  end
end

-- The one moment a player is guaranteed to have just changed modules by hand.
script.on_event(defines.events.on_gui_closed, function(event)
  if event.gui_type == defines.gui_type.entity then fix_single(event.entity) end
end)

script.on_event(defines.events.on_entity_settings_pasted, function(event)
  fix_single(event.destination)
end)

-- The moment a machine is mined, its modules are in the result buffer and are
-- about to become loose items in a bot, a chest or a player's inventory.
-- Converting them here is what stops hidden variants leaking into the world at
-- all; the periodic sweep is only a backstop for anything exotic.
local mined_events = {
  defines.events.on_player_mined_entity,
  defines.events.on_robot_mined_entity,
  defines.events.on_space_platform_mined_entity,
}
for _, event_id in pairs(mined_events) do
  if event_id then
    script.on_event(event_id, function(event)
      normalize_inventory(event.buffer)
    end)
  end
end

script.on_event(defines.events.on_player_setup_blueprint, function(event)
  sanitize_blueprint(blueprint_from_event(event))
end)

script.on_event(defines.events.on_player_configured_blueprint, function(event)
  sanitize_blueprint(blueprint_from_event(event))
end)

-- Batch worker.
script.on_nth_tick(15, process_sweep)

-- Players carry few items and there are rarely many of them: cheap to keep
-- their inventories clean of hidden variants pulled out of a machine.
script.on_nth_tick(300, function()
  for _, player in pairs(game.players) do
    normalize_inventory(player.get_main_inventory())
    local cursor = player.cursor_stack
    if cursor and cursor.valid_for_read then
      local base_name = BASE_OF[cursor.name]
      if base_name and cursor.name ~= base_name then retarget(cursor, base_name) end
    end
  end
end)

-- Safety net for anything the events above missed. Bots -- and module-inserter
-- style mods -- put modules into an existing machine with no event at all, so
-- this is the only thing that catches them. Once a minute: the sweep runs in
-- small slices, so the cost is spread rather than spiky.
script.on_nth_tick(3600, function()
  if not storage.sweep then start_sweep() end
end)

--------------------------------------------------------------------------------
-- Remote interface
--------------------------------------------------------------------------------
-- /c remote.call("quality-scaling-research", "resweep")
-- Forces an immediate re-check of every machine, if anything ever looks stale.
remote.add_interface("quality-scaling-research", {
  resweep = start_sweep,
})
