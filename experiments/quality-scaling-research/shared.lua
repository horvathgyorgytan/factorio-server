-- Shared between the data stage and control stage. Must not touch `data` or
-- `game` -- both stages require this file.

local shared = {}

-- Number of research levels. Each level adds STEP of the module's BASE effect,
-- so level 6 = base * (1 + 6*0.2) = 2.2x.
shared.MAX_LEVEL = 6
shared.STEP = 0.2

-- The three vanilla quality modules. Their effects are startup data and can
-- never change in a running save, so the mod generates a hidden, stronger copy
-- of each one per level and swaps the copies in behind the player's back.
shared.BASE_MODULES = {"quality-module", "quality-module-2", "quality-module-3"}

shared.TECH_PREFIX = "qsr-quality-efficiency-"

function shared.variant_name(base_name, level)
  return base_name .. "-qsr-" .. level
end

-- Effect at a given level, rounded to 4 decimals so float noise never leaks
-- into a tooltip as "+3.0000000001%".
function shared.scaled(base_value, level)
  local v = base_value * (1 + shared.STEP * level)
  return math.floor(v * 10000 + 0.5) / 10000
end

return shared
