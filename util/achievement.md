Achievement
=====

Achievement (or Goals in-game) is a feature in the game that give players rewards based on their accomplished goals.
Hence, achievement.

This file will document how the achievement system works based on the database.

The notes use the 59.4 master databases and the extracted game client. In the client's Lua tree,
`common/model/achievement/converter.lua` handles goal text and progress targets,
`common/model/achievement/detail.lua` handles Challenge navigation, and
`common/live_type.lua` defines Live modes.

Achievement Type
-----

In the database, there are various kinds of achievement types, indicated by the `achievement_type` column in
`achievement_m` table. These kinds needs to be checked only at certain events (such as when scouting or clearing live
show) and they also have parameters from `params1` to `params11`.

Certain params may have additional information in parenthesis, such as:
* `compare <op>` - Checked conditionals. Let `a` is the value to be tested and `b` is the parameter value, \<op\> can be:
  * `equal` - Checked condition must be exact value (`a == b`).
  * `less than or equal` - Checked condition is less than or equal of specific value (`a <= b`).
  * `greater than or equal` - Checked condition is equal or greater than of specific value (`a >= b`).
* `unknown` - It is unknown what to do with this value.
* `local track` - The increment value is tracked in this achievement only. This implies "compare greater than or equal".
* `recursive track` - The value is tracked across previous achievement. This implies "compare greater than or equal".
* `global track` - The value is tracked based on player stats. This implies "compare greater than or equal".
* `behavior` - Changes certain behavior when comparing certain constraints.

Below is the list of achievement types and their corresponding parameters:

### Live Clear (Type 1)

When to check: Clearing a live show.

* `params1` - Amount of live show to clear (local track).

### Live Clear with Difficulty (Type 2)

When to check: Clearing a live show.

* `params1` - Difficulty number (1 Easy, 2 Normal, 3 Hard, 4 Expert) (compare equal).
* `params2` - Amount of live show to clear (local track).

### Live Clear with Score Rank (Type 3)

When to check: Clearing a live show.

* `params1` - Score rank (1 S, 2 A, 3 B, 4 C) (compare less than or equal).
* `params2` - Amount of live show to clear (local track).

### Live Clear with Combo Rank (Type 4)

When to check: When clearing a live show.

* `params1` - Combo rank (1 S, 2 A, 3 B, 4 C) (compare less than or equal).
* `params2` - Amount of live show to clear (local track).

### UR Challenge (Type 6)

When to check: Clearing a live show.

* `params1` - Group ID in `achievement_unit_group_m` (specific cards).
* `params2` - Team requirement (behavior). The type 6 description templates define
  * 1 = include all group members
  * 2 = include at least one group member (seems to be default for all)
  * 3 = use only group members

### Live Clear with At Least 1 Specific Character (Type 7)

When to check: Clearing a live show.

* `params1` - Character `unit_type_id` in `unit_m` table (compare equal).
* `params2` - Amount of live show to clear (local track).

### Live Clear with Specific Song and Unit (Type 9)

When to check: When clearing a live show.

* `params1` - `live_track_id` in `live_track_m` table (compare equal).
* `params2` - `achievement_unit_type_group_id` in `achievement_unit_type_group_m` table (compare equal).
* `params3` - Team requirement (behavior).
  * 1 = Include every unit type in the group. Other unit types are allowed.
  * 2 = Include at least one unit type from the group.
  * 3 = Use only unit types from the group. Repeats are allowed, and the team can omit group members.

### Scouting (Type 10)

When to check: Scouting.

* `params1` - `secretbox_id` in the server (1 = μ's Regular, 2 = μ's Honor, 61 = Aqours Regular, 62 = Aqours Honor) (compare equal).
* `params3` - Amount of members to scout (recursive track).

### Practice (Type 11)

When to check: Practicing member.

* `params1` - Number of members used as practice materials (recursive track). Using several members in one Practice counts each member.

### Skill Level Practice (Type 13)

When to check: Practicing member.

* `params1` - Target skill level (compare greater than or equal).

### Collect Different Members in Album (Type 18)

When to check: Scouting, Present Box, Clearing a live show.

* `params1` - Amount of different members to collect (recursive track).

### Idolize Different Members in Album (Type 19)

When to check: Scouting, Present Box, Clearing a live show, Idolizing member.

* `params1` - Amount of different members to idolize (recursive track).

### Max Bond Different Members in Album (Type 20)

When to check: Clearing a live show.

* `params1` - Amount of different members to max bond (recursive track).

### Max Level Different Members in Album (Type 21)

When to check: Practicing member.

* `params1` - Amount of different members to max level after being idolized (recursive track).

### Main Story (Type 23)

When to check: Clearing a main story.

* `params1` - `scenario_id` in `scenario_m` table (compare equal).

### Friends (Type 26)

When to check: Anywhere

* `params1` - Number of friends (global track).

### Login (Type 27)

When to check: Getting login bonus.

* `params1` - Amount of login required (local track).

### Single Login (Type 29)

When to check: Getting login bonus.

No parameters.

### Rank Up (Type 30)

When to check: Clearing a live show, Present Box (EXP-related present only).

* `params1` - Player level (recursive track).

### Live Clear Once with Specific Song (Type 32)

When to check: Clearing a live show.

* `params1` - `live_track_id` in `live_m` (compare equal).

### Idolize Card of Specific Character (Type 33)

When to check: Scouting, Present Box, Clearing a live show, Idolizing member.

* `params1` - Character `unit_type_id` in `unit_m` table (compare equal).
* `params2` - Amount to idolize (local track).

### Live Clear with Specific Song (Type 37)

When to check: Clearing a live show.

Note: This seems used for limited-time achievement only.

* `params1` - `live_track_id` in `live_m` (compare equal).
* `params2` - Amount of live show to clear (local track).

### Special Practice (Type 38)

When to check: Idolizing a member. The client's Challenge button opens the Special Practice screen.

* `params1` - Number of Special Practices to perform (local track). The only row, `10380001`, requires one.

NPPS4's checker currently requires `params1` to be null to match, while both its progress target and completion check require a value. The shipped goal therefore cannot match.

### Live Clear Advanced (Type 50)

When to check: Clearing a live show.

* `params1` - `live_track_id` in `live_m` or `null` for no live track requirement (compare equal).
* `params2` - Difficulty (1 = Easy, 2 = Normal, 3 = Hard, 4 = Expert, 6 = Master), or `null` for no difficulty requirement (compare equal).
* `params3` - Song attribute (1 = Smile, 2 = Pure, 3 = Cool) or `null` for no song attribute requirement (compare equal).
* `params4` - Live mode (`const.LIVE_TYPE`), or `null` for no mode requirement (compare equal).
* `params5` - Score rank (1 S, 2 A, 3 B, 4 C) or `null` for no score rank requirement (compare less than or equal).
* `params6` - Combo rank (1 S, 2 A, 3 B, 4 C) or `null` for no combo rank requirement (compare less than or equal).
* `params7` - Group kind (behavior).
  * 1 = specific cards
  * 2 = character types
* `params8` - Depends on `params7` (behavior):
  * If it's 1: group ID in `achievement_unit_group_m`
  * If it's 2: unit type group ID in `achievement_unit_type_group_m` for character types.
  * `null` means there is no group requirement (`params7` is `null`).
* `params9` - Team requirement (behavior).
  * 1 = Include every group member. Other team members are allowed.
  * 2 = Include at least one group member.
  * 3 = Use only group members, at least 1 from it. Other team members outside group are **not** allowed.
  * `null` means there's no team requirement (`params8` is `null`).
* `params10` - Amount of live show to clear (local track).
* `params11` - If 1, it must be swing note. (compare equal)

Example: For a Printemps character group (`params7 = 2`), a team with Honoka, Hanayo, Kotori, and six other characters
satisfies modes 1 and 2. A team of nine Honoka cards satisfies modes 2 and 3.

### Album and Favorite Points (Type 51)

When to check: Depends on the goal mode (see `params1`).

* `params1` - Goal mode (behavior).
  * 1 = Collect different cards.
  * 2 = Idolize different cards.
  * 3 = Max bond different idolized cards.
  * 4 = Max level different idolized cards.
  * 6 = Earn Favorite Points.
* `params2` - Depends on `params1` and `params4` (behavior):
  * If `params1` is 6 and `params4` is 1: Unit group ID in `achievement_unit_group_m`
  * Otherwise: Group ID in `achievement_unit_type_group_m`
* `params3` - Number of different cards or Favorite Points required (compare greater than or equal).
* `params4` - Group kind for Favorite Points goals (behavior).
  * 1 = Specific cards.
  * 2 = Character types.

### Login Part 2 (Type 52)

When to check: Getting login bonus.

* `params1` - Amount of login required. (recursive track)

### Clear Specific Achievement Category (Type 53)

When to check: When completing achievement.

* `params1` - Achievement category in `achievement_category_m`. (compare equal)
* `params2` - Amount of achievement to clear. (global track)
* `params3` - Goal tab ID in `achievement_filter_category_m`. The Challenge button switches the Goals list to this tab.

### Collect Items (Type 55)

When to check: Receiving the specified item. The 59.4 database has one chain of 70 Love Gem Pieces milestones.

* `params1` - `item_id` in `kg_item_m` (compare equal).
* `params2` - Always 1 (unknown).
* `params3` - Item count required and the client's progress target (compare greater than or equal).
* `params5` - Zero-based milestone index. It runs from 0 to 69 in `achievement_story_m` chain order (compare equal).
  Its runtime purpose is unknown.

NPPS4 compares progress against `params3`, but its maximum-progress method returns the item ID in `params1`.

### April Fools' Login Goal Link (Type 56)

When to check: Unknown.

* `params1` - `achievement_id` of the μ's April Fools' login goal (`10290081`, type 29).
* `params2` - `achievement_id` of the Aqours April Fools' login goal (`10290082`, type 29).

Note: The only type 56 row is a hidden dummy for April 1, 2020. Each referenced login goal unlocks its own story-reading goal.

### Clearing Main Story (Type 57)

When to check: Clearing a main story.

* `params1` - Amount of main story to clear. (recursive track)

### Total Live Clear (Type 58)

When to check: Clearing a live show.

* `params1` - Amount of live show to clear. (recursive track)

### Unlock Main Story (Type 59)

When to check: Clearing a live show.

* `params1` - Amount of main story to unlock. (recursive track)

### Calendar Login Goals (Type 60)

When to check: Getting login bonus.

* `params1` - Month of the start date.
* `params2` - Day of the month of the start date.
* `params3` - Number of login days required. All type 60 rows use 0 (unknown).

Note: This matches with compare greater or equal of the month/day. The shipped goals direct players to the Goals list
for the required login count.
