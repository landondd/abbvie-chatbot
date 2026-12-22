# Imports
import pandas as pd
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
import config

# Load everything once when this file is imported
    # Embedding model and the Chroma database
model = SentenceTransformer(config.embedding)
client = chromadb.PersistentClient(path=str(config.chroma), settings=Settings(anonymized_telemetry=False))
collection = client.get_collection(config.collection_name)

    # Final data (topics were saved as "a; b" -> back to lists)
tweets_df = pd.read_csv(config.data_processed / "tweets_final.csv", encoding="utf-8-sig")
press_df = pd.read_csv(config.data_processed / "press_final.csv", encoding="utf-8-sig")
tweets_df["topics"] = tweets_df["topics"].str.split("; ")

    # Original tweets only: no replies, retweets, video descriptions or duplicates
original_tweets = tweets_df[tweets_df["use_for_retrieval"]]


# Search filter shared by both search tools: platform, plus topic and audience if given
def make_filter(platform, topic, audience):
    filters = [{"platform": platform}]
    if topic:
        filters.append({"topics": {"$contains": topic}})
    if audience:
        filters.append({"audience": audience})
    if len(filters) == 1:
        return filters[0]
    return {"$and": filters}


# Tool 1: tweets most similar in meaning to the query
def search_tweets(query, topic=None, audience=None, n=5):
    query_embedding = model.encode([query], normalize_embeddings=True)
    results = collection.query(query_embeddings=query_embedding, n_results=n, where=make_filter("tweet", topic, audience))

    tweets = []
    for document, metadata in zip(results["documents"][0], results["metadatas"][0]):
        tweets.append({
            "text": document,
            "date": metadata["date"],
            "topics": metadata["topics"],
            "audience": metadata["audience"],
            "total_engagement": metadata["total_engagement"],
        })
    return tweets


# Tool 2: press releases most similar in meaning to the query (full release, not just the matching chunk)
def search_press_releases(query, topic=None, audience=None, n=3):
    query_embedding = model.encode([query], normalize_embeddings=True)
    results = collection.query(query_embeddings=query_embedding, n_results=n * 5, where=make_filter("press_release", topic, audience))

    releases = []
    seen_rows = []
    for metadata in results["metadatas"][0]:
        row_id = metadata["row_id"]
        if row_id in seen_rows:
            continue
        seen_rows.append(row_id)

        release = press_df[press_df["row_id"] == row_id].iloc[0]
        releases.append({
            "title": metadata["title"],
            "date": metadata["date"],
            "topics": metadata["topics"],
            "audience": metadata["audience"],
            "text": release["text_no_boilerplate"],
            "complete": not release["is_truncated"],      # False -> the original was cut off at Excel's 32,767-character limit
        })
        if len(releases) == n:
            break
    return releases


# Tool 3: the tweets with the most engagement (press releases have no engagement data)
def top_engaging_posts(topic=None, audience=None, n=5):
    df = original_tweets
    if topic:
        df = df[df["topics"].apply(lambda topics: topic in topics)]
    if audience:
        df = df[df["audience"] == audience]
    df = df.sort_values("total_engagement", ascending=False).head(n)

    posts = []
    for _, row in df.iterrows():
        posts.append({
            "text": row["text"],
            "date": row["date"][:10],
            "topics": row["topics"],
            "audience": row["audience"],
            "total_engagement": int(row["total_engagement"]),
        })
    return posts


# Tool 4: average engagement by topic or by audience
def engagement_stats(group_by, audience=None, topic=None):
    df = original_tweets
    if audience:
        df = df[df["audience"] == audience]
    if topic:
        df = df[df["topics"].apply(lambda topics: topic in topics)]

    # One row per topic, so a tweet with 2 topics counts towards both
    if group_by == "topic":
        df = df.explode("topics")
        column = "topics"
    else:
        column = "audience"

    stats = df.groupby(column)["total_engagement"].agg(["count", "mean", "median"]).round(1)
    stats = stats[stats["count"] >= 5]                       # groups under 5 posts are too small to trust
    stats = stats.sort_values("mean", ascending=False)
    return stats.reset_index().to_dict(orient="records")


# Test each tool (only runs when this file is run directly, not when the agent imports it)
if __name__ == "__main__":
    pass
    # print(search_tweets("psoriasis clinical trial results", n=2))
    # for release in search_press_releases("new cancer drug approval", topic="regulatory & approvals"):
    #     print(release["title"], len(release["text"]))
    # print(top_engaging_posts(audience="HCP / Clinical / R&D", n=3))
    # print(engagement_stats("topic", audience="HCP / Clinical / R&D"))