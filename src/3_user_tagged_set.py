# Imports
import pandas as pd
import config

# Load each sheet from the raw excel data
tweets_df = pd.read_excel(config.raw_excel, sheet_name=config.sheet_twitter)
press_df = pd.read_excel(config.raw_excel, sheet_name=config.sheet_press)

# Row IDs that match the Excel row number
tweets_df.insert(0, "row_id", tweets_df.index + 2)
press_df.insert(0, "row_id", press_df.index + 2)


# 1 Random sample: 20 tweets + 10 press releases
tweet_sample = tweets_df.sample(20, random_state=1)
press_sample = press_df.sample(10, random_state=1)


# 2 One table to tag by hand
    # 2.1 Tweets: the tweet text
tweet_set = pd.DataFrame({
    "sheet": "tweets",
    "row_id": tweet_sample["row_id"],
    "text": tweet_sample["post copy"].str.strip(),
})

    # 2.2 Press releases: title + the first 600 characters
press_set = pd.DataFrame({
    "sheet": "press",
    "row_id": press_sample["row_id"],
    "text": press_sample["title"] + " || " + press_sample["verbatim"].str[:600],
})

    # 2.3 Combine and add blank columns for my tags
user_set = pd.concat([tweet_set, press_set], ignore_index=True)
user_set["my_topics"] = ""
user_set["my_audience"] = ""


# 3 Save the blank sheet (fill it in, then save as user_tagged_set.csv)
user_set.to_csv(config.data_processed / "user_tagged_set_blank.csv", index=False, encoding="utf-8-sig")


# 4 Numbered key to tag with
# print("\nTopic numbers:")
# for number, topic in enumerate(config.topic_definitions, start=1):
#     print(number, topic, "-", config.topic_definitions[topic])
# print("\nAudience numbers:")
# for number, audience in enumerate(config.audience_definitions, start=1):
#     print(number, audience, "-", config.audience_definitions[audience])
