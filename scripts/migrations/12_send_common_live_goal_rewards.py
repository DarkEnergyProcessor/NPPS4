import npps4.script_dummy  # isort:skip

import sqlalchemy

import npps4.const
import npps4.db.main
import npps4.idol
import npps4.system.live
import npps4.system.reward

revision = "12_send_common_live_goal_rewards"
prev_revision = "11_museum_achievement_fix"

DIFFICULTY_NAMES = {1: "Easy", 2: "Normal", 3: "Hard", 4: "Expert", 6: "Master"}
GOAL_NAMES_JP = {
    npps4.const.LIVE_GOAL_TYPE.SCORE: "スコア",
    npps4.const.LIVE_GOAL_TYPE.COMBO: "コンボ",
    npps4.const.LIVE_GOAL_TYPE.CLEAR: "クリア回数",
}
RANK_NAMES = {1: "S", 2: "A", 3: "B", 4: "C"}


async def main(context: npps4.idol.BasicSchoolIdolContext):
    query = (
        sqlalchemy.select(npps4.db.main.LiveClear, npps4.db.main.User)
        .join(npps4.db.main.User, npps4.db.main.User.id == npps4.db.main.LiveClear.user_id)
        .where(npps4.db.main.LiveClear.clear_cnt > 0)
    )
    explicit_goals_by_chart: dict[int, bool] = {}
    reward_count = 0

    async for live_clear, user in await context.db.main.stream(query):
        live_difficulty_id = live_clear.live_difficulty_id
        if live_difficulty_id not in explicit_goals_by_chart:
            explicit_goals = await npps4.system.live.get_goal_list_by_live_difficulty_id(context, live_difficulty_id)
            explicit_goals_by_chart[live_difficulty_id] = bool(explicit_goals)
        if explicit_goals_by_chart[live_difficulty_id]:
            continue

        goal_ids = await npps4.system.live.get_achieved_goal_id_list(context, live_clear)
        if not goal_ids:
            continue

        live_setting = await npps4.system.live.get_live_setting_from_difficulty_id(context, live_difficulty_id)
        if live_setting is None:
            print(f"Missing live setting for chart {live_difficulty_id}")
            continue

        track = await npps4.system.live.get_live_track_info(context, live_setting.live_track_id)
        title_en = (track.name_en or "").strip() or track.name
        difficulty = DIFFICULTY_NAMES.get(live_setting.difficulty, str(live_setting.difficulty))

        for goal_id in goal_ids:
            _, goal_type, rank = npps4.system.live.extract_common_goal_id(goal_id)
            rank_name = RANK_NAMES[rank]
            message_jp = f"「{track.name}」({difficulty}) {GOAL_NAMES_JP[goal_type]}ランク{rank_name}"
            message_en = f"{title_en} ({difficulty}) · {goal_type.name.title()} Rank {rank_name}"
            for item in await npps4.system.live.get_goal_rewards(context, [goal_id]):
                await npps4.system.reward.add_item(context, user, item, message_jp, message_en)
                reward_count += 1

    print(f"Queued {reward_count} common live goal rewards for present boxes")
