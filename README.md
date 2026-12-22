AbbVie Social Media Chatbot

Note: The cleaned data is included. 

HOW TO USE

1. Set up (once):
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   Add ANTHROPIC_API_KEY=your_key to a .env file in chat_bot

2. Start the chatbot:
   chainlit run src/app.py

The cleaned data and the vector database are included, so step 2 is all you need to use the chatbot. Run the pipeline below only to rebuild them from the raw Excel file.

PIPELINE

raw Excel ->
  1 explore, 2 clean, 3 answer key, 4 Claude tags, 5 evaluate, 6 vector db, chatbot

1. python src/1_eda.py - reads the raw Excel and prints the checks behind the issue log. Saves nothing.
2. python src/2_data_cleaning.py - saves tweets_clean.csv, press_clean.csv and change_log.csv
3. python src/3_user_tagged_set.py - saves user_tagged_set_blank.csv. Tag it by hand, then save it as user_tagged_set.csv
4. python src/4_claude_tagging.py - Claude Haiku tags every post and saves claude_tags_run1.jsonl. This uses API credits. If it stops, run it again and it skips posts already tagged.
5. python src/5_evaluate_claude_tags.py - scores Claude against the answer key and saves tweets_final.csv, press_final.csv and tag_change_log.csv
6. python src/6_build_vector_db.py - deletes and rebuilds chroma_db from the final data

All outputs go to data/processed. Steps must run in order, because each one reads the files the step before it saved.

HOW CHATBOT WORKS

Steps:
1. Write: Claude Sonnet 5.5 chooses which tools to use (up to 5 rounds), then writes a draft.
2. Check: Claude Haiku 5.5 checks facts, claims, copying, voice and format. Code checks tweet length.
3. Revise: if there are problems, Sonnet fixes them once.

Tool List:
1. search_tweets: similar past tweets, filtered by topic or audience
2. search_press_releases:searches release chunks, returns the full release
3. top_engaging_posts: the tweets with the most engagement
4. engagement_stats: mean and median engagement by topic or audience


FILES

src
  1_eda.py - explore the data and presents issue log of 24 problems at the top
  2_data_cleaning.py - fix issues and save the clean data
  3_user_tagged_set.py - sample 30 posts to tag by hand as an answer key
  4_claude_tagging.py - re-tag every post with Claude
  5_evaluate_claude_tags.py - score the tags against the answer key and save the final data
  6_build_vector_db.py - chunk, embed and load into Chroma
  config.py- paths, models and label definitions
  tools.py - the 4 agent tools
  agent.py - the LangGraph agent
  app.py - the Chainlit interface


OTHER

Vector database: 

Chroma with bge-small-en-v1.5 embeddings. 857 tweets plus press releases in 1,000-character chunks.

Testing: 

12 prompts covering tweets, press releases, data questions, follow-ups, overclaims, made-up drugs and off-topic requests. 