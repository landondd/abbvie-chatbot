# Imports
import pandas as pd
import config

# Load each sheet from the raw excel data
tweets_df = pd.read_excel(config.raw_excel, sheet_name=config.sheet_twitter)
press_df = pd.read_excel(config.raw_excel, sheet_name=config.sheet_press)

# Row IDs that match the Excel row number
tweets_df.insert(0, "row_id", tweets_df.index + 2)
press_df.insert(0, "row_id", press_df.index + 2)

# Change log: every value changed by hand gets a row here
change_log = []

def log_change(sheet, row_id, column, old, new, reason):
    change_log.append({"sheet": sheet, "row_id": row_id, "column": column, "old": old, "new": new, "reason": reason})


# 1 Columns
    # 1.1 Issues 1, 15: rename columns to lowercase_with_underscores
tweets_df = tweets_df.rename(columns={
    "post copy": "text",
    "Likes": "likes",
    "Shares": "shares",
    "Comments": "comments",
    "Total Engagments (DO NOT TOUCH)": "total_engagement",
    "Radiotherapeutic (RT)": "radiotherapeutic",
})
press_df = press_df.rename(columns={
    "verbatim": "text",
    "Radiotherapeutic": "radiotherapeutic",
    "Notes ": "notes",
})

    # 1.2 Issues 2, 16, 17: drop columns that are 100% blank
tweets_df = tweets_df.drop(columns=["radiotherapeutic"])
press_df = press_df.drop(columns=["radiotherapeutic", "notes"])

    # 1.3 Issue 6: blank likes means 0 likes
tweets_df["likes"] = tweets_df["likes"].fillna(0).astype(int)

    # 1.4 Check: likes + shares + comments should equal total engagement
engagement_adds_up = tweets_df["likes"] + tweets_df["shares"] + tweets_df["comments"] == tweets_df["total_engagement"]
assert engagement_adds_up.all(), "Engagement parts don't add up"

# print("Tweets columns:", tweets_df.columns.tolist())
# print("Press columns:", press_df.columns.tolist())


# 2 Tweet flags
    # 2.1 Issues 7, 9: replies, retweets and video descriptions
tweets_df["text"] = tweets_df["text"].str.strip()
tweets_df["is_reply"] = tweets_df["text"].str.startswith("@")
tweets_df["is_retweet"] = tweets_df["text"].str.startswith("RT @")
tweets_df["is_video_desc"] = tweets_df["text"].str.contains("[Video description", regex=False)

    # 2.2 Issue 10: duplicate texts - keep the copy with the most engagement, flag the rest
tweets_df = tweets_df.sort_values("total_engagement", ascending=False)
tweets_df["is_duplicate_copy"] = tweets_df["text"].duplicated(keep="first")
tweets_df = tweets_df.sort_values("row_id")

    # 2.3 Tweets the chatbot can learn AbbVie's voice from
tweets_df["use_for_retrieval"] = ~(tweets_df["is_reply"] | tweets_df["is_retweet"] | tweets_df["is_video_desc"] | tweets_df["is_duplicate_copy"])

# print("\nTweet flags:\n", tweets_df[["is_reply", "is_retweet", "is_video_desc", "is_duplicate_copy"]].sum())
# print("Tweets usable for retrieval:", tweets_df["use_for_retrieval"].sum(), "of", len(tweets_df))


# 3 Press release fixes
    # 3.1 Issue 22: flag releases cut off at Excel's cell limit
excel_limit = 32767
press_df["is_truncated"] = press_df["text"].str.len() >= excel_limit

    # 3.2 Issue 23: epcoritamab title on a row whose text and link are the BOTOX Cosmetic Day release
mistitled = press_df["title"].str.contains("Epcoritamab", regex=False) & press_df["link"].str.contains("botox-cosmetic-onabotulinumtoxina-day", regex=False)
assert mistitled.sum() == 1, "Expected exactly one mis-titled row"

new_title = "Allergan Aesthetics Celebrates Fourth Annual BOTOX® Cosmetic (onabotulinumtoxinA) Day"
old_title = press_df.loc[mistitled, "title"].item()
row_id = press_df.loc[mistitled, "row_id"].item()
log_change("press", row_id, "title", old_title, new_title, "Title belonged to the epcoritamab release; text and link are the BOTOX Cosmetic Day release")
press_df.loc[mistitled, "title"] = new_title
press_df["needs_tag_review"] = mistitled

    # 3.3 Boilerplate: standard sections at the end of releases (safety info, About AbbVie, legal text)
boilerplate_headings = ["About AbbVie", "About Allergan", "Forward-Looking Statements",
                        "Important Safety Information", "Indication and Important Safety"]

def remove_boilerplate(text):
    cut = len(text)
    for heading in boilerplate_headings:
        position = text.find(heading)
        if position != -1 and position < cut:
            cut = position
    return text[:cut].strip()

press_df["text_no_boilerplate"] = press_df["text"].apply(remove_boilerplate)

# print("\nTruncated press releases:", press_df["is_truncated"].sum())
# print("Press text kept after removing boilerplate:", round(100 * press_df["text_no_boilerplate"].str.len().sum() / press_df["text"].str.len().sum()), "%")


# 4 Topics
    # 4.1 Issues 3, 18: two topics glued together with a single "/" -> split into two
glued_topics = {
    "conferences & outreach / research & publications": ["conferences & outreach", "research & publications"],
    "patents / clinical treatment news/update": ["patents", "clinical treatment news/update"],
    "research & publications / motivation & support": ["research & publications", "motivation & support"],
}

    # 4.2 Issues 4, 19: every raw label -> one of 11 clean labels
topic_map = {
    "company announcement": "company announcement",
    "compant announcement": "company announcement",
    "company update": "company announcement",
    "conferences & outreach": "conferences & outreach",
    "conferenes & outreach": "conferences & outreach",
    "conferencs & outreach": "conferences & outreach",
    "conference & outreach": "conferences & outreach",
    "conferences & events": "conferences & outreach",
    "research & publications": "research & publications",
    "research & publication": "research & publications",
    "research and publications": "research & publications",
    "general disease info / awareness": "general disease info / awareness",
    "general diease info / awareness": "general disease info / awareness",
    "general diesase info / awareness": "general disease info / awareness",
    "general disease info / Awareness": "general disease info / awareness",
    "motivation & support": "motivation & support",
    "motivation and support": "motivation & support",
    "partnership": "partnership",
    "parnter": "partnership",
    "partnershiphip / organizational update": "partnership",
    "new hire / employee update": "new hire / employee update",
    "new hires / employee updates": "new hire / employee update",
    "new hires / employee update": "new hire / employee update",
    "new hire / employee upate": "new hire / employee update",
    "financial results": "financial results",
    "earnings call": "financial results",
    "clinical trial": "clinical trials & treatment news",
    "clinical study": "clinical trials & treatment news",
    "clinical treatment news/update": "clinical trials & treatment news",
    "patents": "regulatory & approvals",
    "patent": "regulatory & approvals",
    "other": "other",
    "othera": "other",
    "parents": "other",
}

    # 4.3 Clean one row of topics: split on "//", un-glue, map to clean labels, drop repeats
def clean_topics(raw):
    clean = []
    for label in raw.split("//"):
        label = label.strip()
        for part in glued_topics.get(label, [label]):
            topic = topic_map[part]
            if topic not in clean:
                clean.append(topic)
    return clean

    # 4.4 Keep the original topics, add the clean list
tweets_df = tweets_df.rename(columns={"topics": "topics_raw"})
press_df = press_df.rename(columns={"topics": "topics_raw"})
tweets_df["topics"] = tweets_df["topics_raw"].apply(clean_topics)
press_df["topics"] = press_df["topics_raw"].apply(clean_topics)

    # 4.5 "parents" meaning is unclear -> flag for review
tweets_df["needs_tag_review"] = tweets_df["topics_raw"].str.contains("parents", regex=False)

# print("\nTweet topics after:\n", tweets_df["topics"].explode().value_counts())
# print("\nPress topics after:\n", press_df["topics"].explode().value_counts())


# 5 Audience
    # 5.1 Issues 5, 20: one set of audience labels for both sheets
audience_map = {
    "all": "all",
    "investors": "investors",
    "investor": "investors",
    "HCP / Clinical / R&D": "HCP / Clinical / R&D",
    "patients/caregivers": "patients / caregivers",
}

tweets_df = tweets_df.rename(columns={"audience": "audience_raw"})
press_df = press_df.rename(columns={"audience": "audience_raw"})
tweets_df["audience"] = tweets_df["audience_raw"].map(audience_map)
press_df["audience"] = press_df["audience_raw"].map(audience_map)
assert tweets_df["audience"].notna().all() and press_df["audience"].notna().all(), "Unmapped audience label"

    # 5.2 Fix one row's audience, found by a piece of its text, and log it
def fix_audience(df, sheet, column, find_text, new_audience, reason):
    row = df[column].str.contains(find_text, regex=False)
    assert row.sum() == 1, "Expected one row for: " + find_text
    log_change(sheet, df.loc[row, "row_id"].item(), "audience", df.loc[row, "audience"].item(), new_audience, reason)
    df.loc[row, "audience"] = new_audience

fix_audience(press_df, "press", "title", "Confirms Guidance of Greater Than $15 Billion", "investors", "Sales guidance is financial news aimed at investors")
fix_audience(tweets_df, "tweets", "text", "Adjusted R&D Investment, Full-Year 2022", "investors", "Full-year financial figures are aimed at investors")
fix_audience(tweets_df, "tweets", "text", "#newneal2022", "all", "Retweet about building construction; nothing investor-related")

    # 5.3 Topic looks wrong -> flag for review
for find_text in ["#Fortune500", "@Kay23807927"]:
    tweets_df.loc[tweets_df["text"].str.contains(find_text, regex=False), "needs_tag_review"] = True

# print("\nTweet audience:\n", tweets_df["audience"].value_counts())
# print("\nPress audience:\n", press_df["audience"].value_counts())
# print("Tweets flagged for review:", tweets_df["needs_tag_review"].sum())


# 6 Save
    # 6.1 Topic lists saved as "a; b" so the CSV is readable
tweets_df["topics"] = tweets_df["topics"].str.join("; ")
press_df["topics"] = press_df["topics"].str.join("; ")

    # 6.2 Clean data and change log
tweets_df.to_csv(config.data_processed / "tweets_clean.csv", index=False, encoding="utf-8-sig")
press_df.to_csv(config.data_processed / "press_clean.csv", index=False, encoding="utf-8-sig")
pd.DataFrame(change_log).to_csv(config.data_processed / "change_log.csv", index=False, encoding="utf-8-sig")

# print("\nChange log:\n", pd.DataFrame(change_log)[["sheet", "row_id", "column", "old", "new"]])
