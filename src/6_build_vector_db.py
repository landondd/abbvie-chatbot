# Imports
import shutil
import pandas as pd
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
import config

# Load the final data
tweets_df = pd.read_csv(config.data_processed / "tweets_final.csv", encoding="utf-8-sig")
press_df = pd.read_csv(config.data_processed / "press_final.csv", encoding="utf-8-sig")

# Topics were saved as "a; b" -> back to lists
tweets_df["topics"] = tweets_df["topics"].str.split("; ")
press_df["topics"] = press_df["topics"].str.split("; ")

# Every document going into the database: an id, the text, and extra info (metadata)
ids = []
documents = []
metadatas = []


# 1 Tweets: one document per tweet (only tweets flagged for retrieval)
tweets_df = tweets_df[tweets_df["use_for_retrieval"]]

for _, row in tweets_df.iterrows():
    ids.append("tweet_" + str(row["row_id"]))
    documents.append(row["text"])
    metadatas.append({
        "platform": "tweet",
        "row_id": int(row["row_id"]),
        "date": row["date"][:10],
        "link": row["link"],
        "topics": row["topics"],
        "audience": row["audience"],
        "likes": int(row["likes"]),
        "shares": int(row["shares"]),
        "comments": int(row["comments"]),
        "total_engagement": int(row["total_engagement"]),
    })


# 2 Press releases: split into chunks (boilerplate already removed in data_cleaning)
    # 2.1 Cut text into 1,000-character pieces; each piece repeats the last 200 characters of the one before
def split_into_chunks(text):
    chunks = []
    step = config.chunk_size - config.chunk_overlap
    for start in range(0, len(text), step):
        chunks.append(text[start:start + config.chunk_size])
    return chunks

    # 2.2 One document per chunk; every chunk starts with the release title
for _, row in press_df.iterrows():
    chunks = split_into_chunks(row["text_no_boilerplate"])
    for number, chunk in enumerate(chunks):
        ids.append("press_" + str(row["row_id"]) + "_" + str(number))
        documents.append(row["title"] + "\n\n" + chunk)
        metadatas.append({
            "platform": "press_release",
            "row_id": int(row["row_id"]),
            "date": row["date"][:10],
            "link": row["link"],
            "title": row["title"],
            "topics": row["topics"],
            "audience": row["audience"],
        })

# print("Documents:", len(documents))
# print("Tweets:", len(tweets_df))
# print("Press chunks:", len(documents) - len(tweets_df))
# print("\nExample press chunk:\n", documents[len(tweets_df)])


# 3 Turn every document into 384 numbers (embeddings) so similar meanings sit close together
model = SentenceTransformer(config.embedding)
embeddings = model.encode(documents, normalize_embeddings=True)


# 4 Save into Chroma
    # 4.1 Delete the old database so every run starts fresh
shutil.rmtree(config.chroma, ignore_errors=True)

    # 4.2 Create the database and add every document
client = chromadb.PersistentClient(path=str(config.chroma), settings=Settings(anonymized_telemetry=False))
collection = client.create_collection(config.collection_name, configuration={"hnsw": {"space": "cosine"}})
collection.add(ids=ids, documents=documents, embeddings=embeddings, metadatas=metadatas)

# print("\nDocuments in Chroma:", collection.count())


# 5 Test searches (lower distance = more similar)
def test_search(query, where=None):
    query_embedding = model.encode([query], normalize_embeddings=True)
    results = collection.query(query_embeddings=query_embedding, n_results=3, where=where)
    print("\nSearch:", query, "| Filter:", where)
    for document, distance in zip(results["documents"][0], results["distances"][0]):
        print(round(distance, 3), document[:100].replace("\n", " "))

# test_search("psoriasis clinical trial results", where={"platform": "tweet"})
# test_search("new cancer drug approval", where={"platform": "press_release"})
# test_search("supporting patients and caregivers", where={"audience": "patients / caregivers"})
# test_search("quarterly earnings", where={"topics": {"$contains": "financial results"}})
