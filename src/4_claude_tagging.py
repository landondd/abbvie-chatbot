# Imports
import json
from typing import Literal
import anthropic
import pandas as pd
from dotenv import load_dotenv
from pydantic import BaseModel
import config

# Connect to Claude (the API key is read from .env)
load_dotenv()
client = anthropic.Anthropic()

# Load the clean data
tweets_df = pd.read_csv(config.data_processed / "tweets_clean.csv", encoding="utf-8-sig")
press_df = pd.read_csv(config.data_processed / "press_clean.csv", encoding="utf-8-sig")

# Claude's answers are saved here, one line per post
out_file = config.data_processed / "claude_tags_run1.jsonl"


# 1 The answer format Claude must return
    # 1.1 Only the label names from config are allowed
Topic = Literal[tuple(config.topic_definitions)]
Audience = Literal[tuple(config.audience_definitions)]

    # 1.2 A one-sentence reason, then the tags
class Tags(BaseModel):
    reason: str
    topics: list[Topic]
    audience: Audience


# 2 Instructions for Claude, built from the definitions in config
system_prompt = "You tag AbbVie social media posts and press releases.\n\n"

system_prompt += "TOPICS\n"
for topic, meaning in config.topic_definitions.items():
    system_prompt += "- " + topic + ": " + meaning + "\n"

system_prompt += "\nAUDIENCES\n"
for audience, meaning in config.audience_definitions.items():
    system_prompt += "- " + audience + ": " + meaning + "\n"

system_prompt += "\nRULES\n"
for rule in config.tagging_rules:
    system_prompt += "- " + rule + "\n"

system_prompt += "\nGive a one-sentence reason first, then the tags."

# print(system_prompt)


# 3 Every post to tag
    # 3.1 Tweets: the tweet text
tweet_posts = pd.DataFrame({
    "sheet": "tweets",
    "row_id": tweets_df["row_id"],
    "content": tweets_df["text"],
})

    # 3.2 Press releases: title + full text
press_posts = pd.DataFrame({
    "sheet": "press",
    "row_id": press_df["row_id"],
    "content": "TITLE: " + press_df["title"] + "\n\n" + press_df["text"],
})

posts = pd.concat([tweet_posts, press_posts], ignore_index=True)
posts["post_id"] = posts["sheet"] + "_" + posts["row_id"].astype(str)

    # 3.3 Skip posts Claude already tagged
if out_file.exists():
    done_df = pd.read_json(out_file, lines=True)
    done_ids = done_df["sheet"] + "_" + done_df["row_id"].astype(str)
    posts = posts[~posts["post_id"].isin(done_ids)]

# print("Posts left to tag: ", len(posts))


# 4 Tag each post and save the answer straight away
for _, post in posts.iterrows():
    response = client.messages.parse(
        model=config.model_choice_b,
        max_tokens=1000,
        system=system_prompt,
        messages=[{"role": "user", "content": post["content"]}],
        output_format=Tags,
        output_config={"effort": "low"},
    )
    tags = response.parsed_output

    result = {
        "sheet": post["sheet"],
        "row_id": int(post["row_id"]),
        "reason": tags.reason,
        "topics": tags.topics,
        "audience": tags.audience,
    }
    with open(out_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")


# 5 Check
# tags_df = pd.read_json(out_file, lines=True)
# print("Posts tagged:", len(tags_df))
# print(tags_df.tail(10))
