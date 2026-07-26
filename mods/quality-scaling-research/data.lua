local shared = require("shared")

-- Nothing to do if the quality mod is off -- there are no quality modules to scale.
if not (data.raw.module and data.raw.module["quality-module"]) then return end

local sa = mods["space-age"] ~= nil

--------------------------------------------------------------------------------
-- Hidden module variants
--------------------------------------------------------------------------------
-- One copy of each quality module per research level, identical to the original
-- in every way the player can see (same icon, same name, same -5% speed) except
-- for a larger quality value. control.lua swaps these into machines.
--
-- They deliberately have no recipe and are hidden: the player never crafts,
-- sees or handles them outside a machine's module slots.

local new_items = {}

for _, base_name in pairs(shared.BASE_MODULES) do
  local base = data.raw.module[base_name]
  for level = 1, shared.MAX_LEVEL do
    local variant = table.deepcopy(base)
    variant.name = shared.variant_name(base_name, level)
    -- Display exactly like the real module -- this is the whole illusion.
    variant.localised_name = {"item-name." .. base_name}
    variant.localised_description = base.localised_description or {"item-description." .. base_name}
    variant.hidden = true
    variant.hidden_in_factoriopedia = true
    variant.order = (base.order or "z") .. "-qsr-" .. level
    variant.effect = {
      quality = shared.scaled(base.effect.quality, level),
      -- Speed penalty stays at vanilla -5% at every level, by design.
      speed = base.effect.speed,
    }
    new_items[#new_items + 1] = variant
  end
end

data:extend(new_items)

--------------------------------------------------------------------------------
-- The research ladder
--------------------------------------------------------------------------------
-- Six discrete technologies rather than one infinite one: an infinite tech has a
-- single fixed science-pack list forever, and the whole point here is that the
-- cost ramps from Nauvis packs up to the endgame packs.

local SA_ONLY = {
  ["metallurgic-science-pack"] = true,
  ["electromagnetic-science-pack"] = true,
  ["agricultural-science-pack"] = true,
  ["cryogenic-science-pack"] = true,
  ["promethium-science-pack"] = true,
}

local function usable(list)
  local out = {}
  for _, name in pairs(list) do
    if sa or not SA_ONLY[name] then out[#out + 1] = name end
  end
  return out
end

local P_AUTO = "automation-science-pack"
local P_LOG = "logistic-science-pack"
local P_CHEM = "chemical-science-pack"
local P_PROD = "production-science-pack"
local P_UTIL = "utility-science-pack"
local P_SPACE = "space-science-pack"
local P_MET = "metallurgic-science-pack"
local P_EM = "electromagnetic-science-pack"
local P_AGRI = "agricultural-science-pack"
local P_CRYO = "cryogenic-science-pack"
local P_PROM = "promethium-science-pack"

-- Cost climbs ~1.5x per level, the gentle curve.
local levels = {
  [1] = {count = 300,  time = 30, packs = {P_AUTO, P_LOG},
         prereq = {"quality-module"}},
  [2] = {count = 450,  time = 30, packs = {P_AUTO, P_LOG, P_CHEM},
         prereq = {P_CHEM}},
  [3] = {count = 700,  time = 45, packs = {P_AUTO, P_LOG, P_CHEM, P_PROD},
         prereq = {P_PROD}},
  [4] = {count = 1000, time = 45, packs = {P_AUTO, P_LOG, P_CHEM, P_PROD, P_UTIL, P_SPACE},
         prereq = {P_UTIL, P_SPACE}},
  [5] = {count = 1500, time = 60, packs = {P_AUTO, P_LOG, P_CHEM, P_PROD, P_UTIL, P_SPACE, P_MET, P_EM, P_AGRI},
         prereq = {P_MET, P_EM, P_AGRI}},
  [6] = {count = 2300, time = 60, packs = {P_AUTO, P_LOG, P_CHEM, P_PROD, P_UTIL, P_SPACE, P_MET, P_EM, P_AGRI, P_CRYO, P_PROM},
         prereq = {P_CRYO, P_PROM}},
}

local techs = {}

for level = 1, shared.MAX_LEVEL do
  local def = levels[level]

  local ingredients = {}
  for _, pack in pairs(usable(def.packs)) do
    ingredients[#ingredients + 1] = {pack, 1}
  end

  local prerequisites = usable(def.prereq)
  if level > 1 then
    table.insert(prerequisites, 1, shared.TECH_PREFIX .. (level - 1))
  end

  -- Percentages baked into the description so the tech card states plainly what
  -- it does. The tech has no engine effect -- the mod's script is the effect.
  local q3 = data.raw.module["quality-module-3"].effect.quality
  local total_pct = string.format("%d", level * shared.STEP * 100)
  local q3_pct = string.format("%.1f", shared.scaled(q3, level) * 100)
  local q3_prev = string.format("%.1f", shared.scaled(q3, level - 1) * 100)

  techs[#techs + 1] = {
    type = "technology",
    name = shared.TECH_PREFIX .. level,
    localised_name = {"qsr.technology-name", tostring(level)},
    localised_description = {"qsr.technology-description", total_pct, q3_prev, q3_pct},
    icon = "__quality__/graphics/technology/quality-module-3.png",
    icon_size = 256,
    effects = {},
    prerequisites = prerequisites,
    unit = {
      count = def.count,
      ingredients = ingredients,
      time = def.time,
    },
    order = "e-qsr-" .. level,
  }
end

data:extend(techs)
