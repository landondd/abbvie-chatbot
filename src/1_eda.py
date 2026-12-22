# Imports
import pandas as pd
import config

# Increase display settings
pd.set_option("display.max_rows", 200)
pd.set_option("display.width", 200)
pd.set_option("display.max_colwidth", 120)

# Load each sheet from the raw excel data
tweets_df = pd.read_excel(config.raw_excel, sheet_name=config.sheet_twitter)
press_df = pd.read_excel(config.raw_excel, sheet_name=config.sheet_press)


# Issue Log
    # tweets_df
        # 1. Column names: extra spaces, some capitalized, Radiotherapeutic does not match other df
            # Fix: Replace to lowercase_with_underscores
        # 2. RT Column: Radiotherapeutic (RT) all rows are completely blank
            # Fix: drop
        # 3. Topic separators: multi-topic rows use "//", but some use a single "/" between two topics
            # Fix: change spelling in the mapping table
        # 4. Topic label variant: inconsistent with press_df and misspellings
            # Fix: Mapping table 
        # 5. Audience labels: inconsistent with press_df and misspellings
            # Fix: Mapping table 
        # 6. Likes blank in 559/1244 rows. Checked that blank means 0 likes.
            # Fix: fill blanks with 0.
        # 7. Replies and Retweets: Not great content and low engagement.
            # Fix: flag and remove for retreival 
        # 8. "company announcement" on 84.8% of tweets
            # Fix: keep, but don't use it for retrieval filtering or engagement-by-topic
        # 9. Video descriptions: 149 tweets contain "[Video description:" (68 are replies). Accessibility text, avg engagement 1.43
            # Fix: flag and remove for retrieval
        # 10. Duplicate text: 159 tweets share text with another row (70 distinct texts, 89 extra copies). Reposted campaign lines + repeated video-description replies
            # Fix: flag, keep one copy for retrieval, keep all for engagement counts
        # 11. Length: 53 tweets over 280 characters. Mostly the trailing t.co media link, which X doesn't count - only 5 over 280 without it
            # Fix: no change
        # 12. Engagement very skewed: mean 5.34, median 2, max 537
            # Fix: report medians next to means
        # 13. Q2 2022 spike: mean 10.94 vs median 2.0. 8 of the top 10 tweets posted 23-24 June 2022, no t.co link in text. Q2 mean without them = 3.57
            # Fix: Keep them but I will need to caveat results
        # 14. Content tags: 10 of 20 sampled tweets had wrong tags
            # Fix: Claude-assisted re-tagging

    # press_df
        # 15. Column names: extra spaces, some capitalized, Radiotherapeutic does not match other df
            # Fix: Replace to lowercase_with_underscores
        # 16. Radiotherapeutic Column: all rows are completely blank
            # Fix: drop
        # 17. Notes Column: all rows are completely blank
            # Fix: drop
        # 18. Topic separators: multi-topic rows use "//", but some use a single "/" between two topics
            # Fix: Fix all 17 by hand
        # 19. Topic label variant: inconsistent with tweets_df and misspellings
            # Fix: Mapping table 
        # 20. Audience labels: inconsistent with tweets_df and misspellings
            # Fix: Mapping table 
        # 21. "company announcement" on 79.6% of press releases - barely tells releases apart
            # Fix: keep, but don't use it for retrieval filtering
        # 22. Excel character limit for text: 11 releases are exactly 32,767 characters
            # Fix: flag is_truncated, note as limitation
        # 23. Repeated titles: 14 rows share 7 titles. 12 are legit recurring (dividends, annual conferences). Epcoritamab (2022-10-28) row has the wrong text + link (Allergan BOTOX Cosmetic Day)
            # Fix: keep recurring; correct the mis-titled row
        # 24. No engagement metrics
            # Fix: none


# 1 Check the data 
    # 1.1 tweets_df
# print("\ntweets_df Data:\n")
# print("First 5 Rows: \n", tweets_df.head())
# print("Shape: ", tweets_df.shape)
# print("\nColumns: ", tweets_df.columns.tolist())
# print("\nData Types: \n", tweets_df.dtypes)
# print("\nBlanks: \n", tweets_df.isna().sum())

    # 1.2 press_df
# print("\npress_df Data:\n")
# print("First 5 Rows: \n", press_df.head())
# print("Shape: ", press_df.shape)
# print("\nColumns: ", press_df.columns.tolist())
# print("\nData Types: \n", press_df.dtypes)
# print("\nBlanks: \n", press_df.isna().sum())


# 2 Compare tweets_df and press_df
    # 2.1 Topics
tweet_topic_labels = tweets_df["topics"].str.split("//").explode().str.strip()
press_topic_labels = press_df["topics"].str.split("//").explode().str.strip()
# print("\nTweet topics - individual labels:\n", tweet_topic_labels.value_counts())
# print("Distinct tweet topic labels:", tweet_topic_labels.nunique())
# print("\nPress topics - individual labels:\n", press_topic_labels.value_counts())
# print("Distinct press topic labels:", press_topic_labels.nunique())
# print("\nTweet labels still containing a single '/':\n", tweet_topic_labels[tweet_topic_labels.str.contains("/", regex=False)].value_counts())
# print("\nPress labels still containing a single '/':\n", press_topic_labels[press_topic_labels.str.contains("/", regex=False)].value_counts())
        
        # 2.1.1 Broken topic separators: single '/' vs '//'
single_slash = r"(?<!/)/(?!/)"

        # 2.1.2 View 1: whole topic rows that contain a single '/'
# print("\nTweet topic rows with a single '/':\n",tweets_df.loc[tweets_df["topics"].str.contains(single_slash, regex=True), "topics"].value_counts())
# print("\nPress topic rows with a single '/':\n",press_df.loc[press_df["topics"].str.contains(single_slash, regex=True), "topics"].value_counts())

        # 2.1.3 View 2: individual labels (after splitting on '//') that still contain a '/'
# print("\nTweet labels with a single '/':\n",tweet_topic_labels[tweet_topic_labels.str.contains("/", regex=False)].value_counts())
# print("\nPress labels with a single '/':\n",press_topic_labels[press_topic_labels.str.contains("/", regex=False)].value_counts())

    # 2.2 Audience
# print("\nTweet audience:\n", tweets_df["audience"].value_counts())
# print("\nPress audience:\n", press_df["audience"].value_counts())

    # 2.3 Date ranges
# print("Tweets date range: ", tweets_df['date'].min(), tweets_df['date'].max())
# print("Press release date range: ", press_df['date'].min(), press_df['date'].max())


# 3 Tweets and Press Release text
    # 3.1 Tweet types
text = tweets_df["post copy"].str.strip()
is_reply = text.str.startswith("@")
is_retweet = text.str.startswith("RT @")
# print("Total tweets: ", len(tweets_df))
# print("Replies: ", is_reply.sum(), round(100 * is_reply.sum() / len(tweets_df), 1), "%")
# print("Retweets: ", is_retweet.sum(), round(100 * is_retweet.sum() / len(tweets_df), 1), "%")
    
    # 3.2 Reply engagement
# print("\nAvg engagement - replies (True) vs not (False):\n", tweets_df.groupby(is_reply)["Total Engagments (DO NOT TOUCH)"].mean().round(2))

    # 3.3 Sample replies
# print("\nSample replies:")
# for t in tweets_df.loc[is_reply, "post copy"].sample(5, random_state=1):
#     print(" -", t[:150])

    # 3.4 Duplicated tweets
duplicated_tweet = text.duplicated(keep=False)
# print("\nTweets whose text appears more than once:", duplicated_tweet.sum())
# print("Most repeated tweet texts:\n", text[duplicated_tweet].str[:80].value_counts().head(10))

    # 3.5 Duplicated press release titles
duplicated_title = press_df["title"].duplicated(keep=False)
# print("\nPress releases with a repeated title:", duplicated_title.sum())
# print(press_df.loc[duplicated_title, ["date", "title"]].sort_values("title"))

    # 3.6 Tweet length (in characters)
tweet_length = tweets_df["post copy"].str.len()
# print(tweet_length.describe().round(0))
over_280 = tweet_length > 280
# print("\nTweets over 280 characters:", over_280.sum())
url_pattern = r"https?://\S+"
x_length = tweets_df["post copy"].str.replace(url_pattern, "x" * 23, regex=True).str.len()
# print("\nOver 280 after counting each link as 23:", (x_length > 280).sum())
# print("\nSample tweets over 280 characters:")
# for t in tweets_df.loc[over_280, "post copy"].head(5):
#     print(f"\n({len(t)} chars) {t}")

    # 3.7 Press release text length (in characters)
press_release_length = press_df["verbatim"].str.len()
# print(press_release_length.describe().round(0))
# print("Releases at the maximum length:", (press_release_length == press_release_length.max()).sum())


# 4 Twitter Engagement
    # 4.1 Averages
# print("\nEngagement summary:\n", tweets_df['Total Engagments (DO NOT TOUCH)'].describe().round(2))

    # 4.2 Engagement over time
quarter = tweets_df["date"].dt.to_period("Q")
# print("\nEngagement by quarter:\n", tweets_df.groupby(quarter)['Total Engagments (DO NOT TOUCH)'].agg(["count", "mean", "median"]).round(2))

    # 4.3 Top posts - what do they have in common?
# print("\nTop 10 tweets by engagement:")
# print(tweets_df.nlargest(10, 'Total Engagments (DO NOT TOUCH)')[["date", 'Total Engagments (DO NOT TOUCH)', "topics"]].assign(text=tweets_df["post copy"].str[:70]))


# 5 Tags vs text
# for _, row in tweets_df.sample(20, random_state=42).iterrows():
#     print(f"\n[{row['topics']} | {row['audience']}]\n  {row['post copy'][:200]}")