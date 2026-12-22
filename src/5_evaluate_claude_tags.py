# Imports
import pandas as pd
import config

# Increase display settings
pd.set_option("display.max_rows", 200)
pd.set_option("display.width", 200)
pd.set_option("display.max_colwidth", 120)

# Load the clean data, my answer key and Claude's tags
tweets_df = pd.read_csv(config.data_processed / "tweets_clean.csv", encoding="utf-8-sig")
press_df = pd.read_csv(config.data_processed / "press_clean.csv", encoding="utf-8-sig")
key_df = pd.read_csv(config.data_processed / "user_tagged_set.csv", encoding="utf-8-sig")
claude_df = pd.read_json(config.data_processed / "claude_tags_run1.jsonl", lines=True)

# Topics were saved as "a; b" -> back to lists
tweets_df["topics"] = tweets_df["topics"].str.split("; ")
press_df["topics"] = press_df["topics"].str.split("; ")


# 1 Analysts' and Claude's tags side by side, for every post
    # 1.1 Analysts' tags (press releases have no video descriptions)
tweet_tags = tweets_df[["row_id", "topics", "audience", "is_video_desc"]].assign(sheet="tweets")
press_tags = press_df[["row_id", "topics", "audience"]].assign(sheet="press", is_video_desc=False)
all_df = pd.concat([tweet_tags, press_tags], ignore_index=True)
all_df = all_df.rename(columns={"topics": "analyst_topics", "audience": "analyst_audience"})

    # 1.2 Add Claude's tags
claude_df = claude_df.rename(columns={"topics": "claude_topics", "audience": "claude_audience"})
all_df = all_df.merge(claude_df[["sheet", "row_id", "claude_topics", "claude_audience"]], on=["sheet", "row_id"])

    # 1.3 Rule B: video descriptions are always other / all
def video_rule(row):
    if row["is_video_desc"]:
        return ["other"]
    return row["claude_topics"]

all_df["claude_topics"] = all_df.apply(video_rule, axis=1)
all_df.loc[all_df["is_video_desc"], "claude_audience"] = "all"


# 2 My answer key: numbers -> label names
topic_names = list(config.topic_definitions)
audience_names = list(config.audience_definitions)

def numbers_to_topics(numbers):
    topics = []
    for number in str(numbers).split(";"):
        topics.append(topic_names[int(number) - 1])
    return topics

def number_to_audience(number):
    return audience_names[int(number) - 1]

key_df["key_topics"] = key_df["my_topics"].apply(numbers_to_topics)
key_df["key_audience"] = key_df["my_audience"].apply(number_to_audience)

    # 2.1 Line up my tags with the analysts' and Claude's for the 30 sample posts
key_df = key_df.merge(all_df, on=["sheet", "row_id"])
assert len(key_df) == 30, "Expected 30 answer-key posts"


# 3 Score analysts and Claude against my answer key
    # 3.1 "company announcement" is left out of topic scoring
def drop_company_announcement(topics):
    return [topic for topic in topics if topic != "company announcement"]

def main_topic(topics):
    topics = drop_company_announcement(topics)
    if len(topics) == 0:
        return None
    return topics[0]

def any_topic_match(topics, key_topics):
    shared = set(drop_company_announcement(topics)) & set(drop_company_announcement(key_topics))
    return len(shared) > 0

def exact_topic_match(topics, key_topics):
    return set(drop_company_announcement(topics)) == set(drop_company_announcement(key_topics))

    # 3.2 True/False for each post and each measure
for who in ["analyst", "claude"]:
    key_df[who + "_audience_ok"] = key_df[who + "_audience"] == key_df["key_audience"]
    key_df[who + "_main_topic_ok"] = key_df[who + "_topics"].apply(main_topic) == key_df["key_topics"].apply(main_topic)
    key_df[who + "_any_topic_ok"] = [any_topic_match(a, b) for a, b in zip(key_df[who + "_topics"], key_df["key_topics"])]
    key_df[who + "_exact_topic_ok"] = [exact_topic_match(a, b) for a, b in zip(key_df[who + "_topics"], key_df["key_topics"])]

    # 3.3 % correct for each measure
measures = ["audience_ok", "main_topic_ok", "any_topic_ok", "exact_topic_ok"]

def results_table(df):
    analyst = [df["analyst_" + m].mean() * 100 for m in measures]
    claude = [df["claude_" + m].mean() * 100 for m in measures]
    return pd.DataFrame({"analyst": analyst, "claude": claude}, index=measures).round(0)

# print("\nAccuracy vs my answer key (%, 30 posts):\n", results_table(key_df))
# print("\nTweets only (%, 20 posts):\n", results_table(key_df[key_df["sheet"] == "tweets"]))
# print("\nPress only (%, 10 posts):\n", results_table(key_df[key_df["sheet"] == "press"]))

    # 3.4 Posts where Claude missed the main topic or the audience
claude_missed = key_df[~key_df["claude_main_topic_ok"] | ~key_df["claude_audience_ok"]]
# print("\nPosts Claude missed:", len(claude_missed))
# print(claude_missed[["sheet", "row_id", "key_topics", "analyst_topics", "claude_topics", "key_audience", "analyst_audience", "claude_audience"]])

    # 3.5 How often Claude and the analysts agree, across all posts
same_audience = all_df["analyst_audience"] == all_df["claude_audience"]
same_main_topic = all_df["analyst_topics"].apply(main_topic) == all_df["claude_topics"].apply(main_topic)
# print("\nAll posts - same audience:", round(same_audience.mean() * 100), "%")
# print("All posts - same main topic:", round(same_main_topic.mean() * 100), "%")


# 4 Claude was more accurate -> use Claude's tags (analysts' tags are kept next to them)
    # 4.1 Log every post where Claude changed a tag
all_df["topics_changed"] = [sorted(a) != sorted(b) for a, b in zip(all_df["analyst_topics"], all_df["claude_topics"])]
all_df["audience_changed"] = all_df["analyst_audience"] != all_df["claude_audience"]
tag_changes = all_df[all_df["topics_changed"] | all_df["audience_changed"]]

# print("\nTopics changed:", all_df["topics_changed"].sum())
# print("Audience changed:", all_df["audience_changed"].sum())

    # 4.2 Swap in Claude's tags for one sheet
def use_claude_tags(df, sheet):
    df = df.rename(columns={"topics": "analyst_topics", "audience": "analyst_audience"})
    claude_tags = all_df.loc[all_df["sheet"] == sheet, ["row_id", "claude_topics", "claude_audience"]]
    df = df.merge(claude_tags, on="row_id")
    df = df.rename(columns={"claude_topics": "topics", "claude_audience": "audience"})
    return df

tweets_df = use_claude_tags(tweets_df, "tweets")
press_df = use_claude_tags(press_df, "press")


# 5 Save
    # 5.1 Topic lists saved as "a; b" so the CSV is readable
for column in ["topics", "analyst_topics"]:
    tweets_df[column] = tweets_df[column].str.join("; ")
    press_df[column] = press_df[column].str.join("; ")
for column in ["analyst_topics", "claude_topics"]:
    tag_changes[column] = tag_changes[column].str.join("; ")

    # 5.2 Final data and the log of Claude's tag changes
tweets_df.to_csv(config.data_processed / "tweets_final.csv", index=False, encoding="utf-8-sig")
press_df.to_csv(config.data_processed / "press_final.csv", index=False, encoding="utf-8-sig")
tag_changes.to_csv(config.data_processed / "tag_change_log.csv", index=False, encoding="utf-8-sig")
