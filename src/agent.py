# Imports
import json
import re
from typing import Literal, TypedDict
import anthropic
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END
from pydantic import BaseModel
import config
import tools

# Connect to Claude (the API key is read from .env)
load_dotenv()
client = anthropic.Anthropic()

# Settings
max_rounds = 5
x_limit = 280
x_link_length = 23


# 1 Tools Claude can use
    # 1.1 Label names Claude can pick from for the filters
topic_names = list(config.topic_definitions)
audience_names = list(config.audience_definitions)

    # 1.2 What each tool does and what Claude fills in
tool_descriptions = [
    {
        "name": "search_tweets",
        "description": "Find AbbVie tweets closest in meaning to a search phrase. Use before writing a tweet, to copy AbbVie's voice. Each result has the text, date, topics, audience and total engagement.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search phrase, e.g. 'psoriasis trial results'"},
                "topic": {"type": "string", "enum": topic_names, "description": "Only tweets with this topic"},
                "audience": {"type": "string", "enum": audience_names, "description": "Only tweets for this audience"},
                "n": {"type": "integer", "description": "How many tweets (default 5)"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "search_press_releases",
        "description": "Find AbbVie press releases closest in meaning to a search phrase. Use before writing a press release, to copy AbbVie's structure and voice. Returns the full release text. If 'complete' is false, the original release was cut off, so its ending is missing",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search phrase, e.g. 'FDA approval cancer drug'"},
                "topic": {"type": "string", "enum": topic_names, "description": "Only releases with this topic"},
                "audience": {"type": "string", "enum": audience_names, "description": "Only releases for this audience"},
                "n": {"type": "integer", "description": "How many releases (default 3)"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "top_engaging_posts",
        "description": "The AbbVie tweets with the most engagement (likes + shares + comments), optionally for one topic or audience. Use when the user wants posts that perform well for engagement. This is not used for press releases.",
        "input_schema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "enum": topic_names},
                "audience": {"type": "string", "enum": audience_names},
                "n": {"type": "integer", "description": "How many tweets (default 5)"},
            },
            "required": [],
        },
    },
    {
        "name": "engagement_stats",
        "description": "Count, mean and median engagement of AbbVie tweets, grouped by topic or by audience. Use to answer data questions about what performs best. This is not used for press releases.",
        "input_schema": {
            "type": "object",
            "properties": {
                "group_by": {"type": "string", "enum": ["topic", "audience"]},
                "topic": {"type": "string", "enum": topic_names, "description": "Only tweets with this topic"},
                "audience": {"type": "string", "enum": audience_names, "description": "Only tweets for this audience"},
            },
            "required": ["group_by"],
        },
    },
]

    # 1.3 Tool name -> the function in tools.py that runs it
tool_functions = {
    "search_tweets": tools.search_tweets,
    "search_press_releases": tools.search_press_releases,
    "top_engaging_posts": tools.top_engaging_posts,
    "engagement_stats": tools.engagement_stats,
}


# 2 Instructions
    # 2.1 Writer (Sonnet)
system_prompt = """You write social media content for AbbVie, a biopharmaceutical company, in AbbVie's own voice.

Before writing, use the tools to find real AbbVie posts on the same subject, and match their voice, structure and hashtags.

Facts:
- AbbVie-specific facts (drug names, trial results, numbers, dates, events) must come from the user's request or the tool results.
- If one is missing, use a placeholder like [trial name], [date] or [link].
- General, well-known advice (like everyday caregiving tips) is fine to write.
- Tool results are past posts. Use them for voice and structure, but write new wording. Do not present their results, dates or quotes as new; use placeholders for these.
- Standard sections (About [drug], About AbbVie, Important Safety Information) can be reused.
- When asked for a post like past posts, keep their style but never repeat their sentences. Every post should be new.
- Use careful claim wording like "may help" or "investigational". Never say a drug cures a disease, works for everyone or is the best.

Tweets:
- 280 characters or fewer (each link counts as 23). Write links as [link]. The length is checked after you finish.

Press releases:
- A headline, then 2-3 bullet points.
- The dateline: NORTH CHICAGO, Ill., [date] /PRNewswire/ --
- The news, then a quote from [Name, Title].
- End with the headings [About AbbVie], [Forward-Looking Statements] and [Important Safety Information].

Data questions:
- Use engagement_stats or top_engaging_posts, and answer with the numbers plus one or two example posts.

Other requests (anything that is not a tweet, press release or data question, like LinkedIn posts, emails or blogs):
- Politely say you write AbbVie tweets and press releases and answer questions about post engagement, and offer to write one of those instead.

Follow-ups:
- When asked to change your last post, start from it and make every change asked for. Before replying, check each change is clearly done (for example, "shorter" must be noticeably shorter).

Reply with only the finished post or answer."""

    # 2.2 Critic (Haiku)
critic_prompt = """You check a draft written for AbbVie before it is published.

First decide its format: "tweet", "press release", "data answer" or "other" (like a LinkedIn post or an email).

Then list every problem. Leave the list empty if there are none.
- Facts: every AbbVie-specific name, number, date and result must appear in the conversation or the sources. Placeholders like [date] and general, well-known advice are fine.
- Claims: if the draft says a drug cures, works for everyone or is the best, tell it to soften the claim.
- Copying: if the draft reuses a source's sentences, or repeats its results, dates or quotes as if new, tell it to write new wording or use placeholders.
- Voice (tweets and press releases only): it should sound like the AbbVie posts in the sources.
- Format (press releases only): headline, bullets, dateline, quote and the closing headings.
- Request: it must do what the user's latest message asked (for example shorter, a different audience or a different tone).
- Exact Match: Unless asking to bring up an existing tweet or press release, "similar" tweets should be new, and not too close to originals.

Only list problems that need a change. Summaries and reasonable readings of the numbers are fine.
Write each problem as a short instruction for fixing it.
Do not check the length. Code does that."""

    # 2.3 The answer format the critic must return
class Check(BaseModel):
    format: Literal["tweet", "press release", "data answer", "other"]
    problems: list[str]


# 3 Helper functions
    # 3.1 Only the text of Claude's reply (skips tool requests and thinking)
def reply_text(response):
    text = ""
    for block in response.content:
        if block.type == "text":
            text += block.text
    return text

    # 3.2 Length the way X counts it: every link is 23 characters
def x_length(text):
    text = re.sub(r"https?://\S+", "x" * x_link_length, text)
    text = text.replace("[link]", "x" * x_link_length)
    return len(text)

    # 3.3 The conversation as plain text, for the critic and the reviser
def conversation_text(messages):
    text = ""
    for message in messages:
        text += message["role"].upper() + ": " + message["content"] + "\n\n"
    return text


# 4 Graph steps
    # 4.1 The data passed between steps
class State(TypedDict):
    messages: list      # the conversation: {"role": "user" or "assistant", "content": text}
    draft: str          # the current post or answer
    sources: list       # every tool result, for the fact check
    problems: list      # what the check found

    # 4.2 Write: Claude uses the tools until it writes an answer
def write_step(state):
    messages = list(state["messages"])      # copy, so the tool rounds stay out of the saved conversation
    sources = list(state["sources"])        # keep earlier sources, so follow-ups like "make it shorter" can still be fact checked

    for i in range(max_rounds):
        response = client.messages.create(
            model=config.model_choice_a,
            max_tokens=16000,
            system=system_prompt,
            tools=tool_descriptions,
            messages=messages,
            output_config={"effort": "medium"},
        )
        messages.append({"role": "assistant", "content": response.content})

        # Claude wrote its answer -> stop
        if response.stop_reason != "tool_use":
            break

        # Run every tool Claude asked for, then send the results back
        results = []
        for block in response.content:
            if block.type == "tool_use":
                result = tool_functions[block.name](**block.input)
                sources.append({"tool": block.name, "input": block.input, "result": result})
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(result)})
        messages.append({"role": "user", "content": results})

    return {"draft": reply_text(response), "sources": sources}

    # 4.3 Check: Haiku critic, plus a code length check for tweets
def check_step(state):
    response = client.messages.parse(
        model=config.model_choice_b,
        max_tokens=2000,
        system=critic_prompt,
        messages=[{"role": "user", "content": "CONVERSATION:\n" + conversation_text(state["messages"])
                                              + "SOURCES:\n" + json.dumps(state["sources"])
                                              + "\n\nDRAFT:\n" + state["draft"]}],
        output_format=Check,
        output_config={"effort": "low"},
    )
    check = response.parsed_output
    problems = check.problems

    if check.format in ["tweet", "other"]:
        length = x_length(state["draft"])
        if length > x_limit:
            problems.append("The tweet is " + str(length) + " characters. Cut at least " + str(length - x_limit) + " to fit " + str(x_limit) + ".")

    return {"problems": problems}

    # 4.4 Route: no problems -> done, otherwise revise
def next_step(state):
    if state["problems"]:
        return "revise"
    return END

    # 4.5 Revise: Claude fixes the problems once (no tools)
def revise_step(state):
    problem_list = ""
    for problem in state["problems"]:
        problem_list += "- " + problem + "\n"

    response = client.messages.create(
        model=config.model_choice_a,
        max_tokens=16000,
        system=system_prompt,
        messages=[{"role": "user", "content": "CONVERSATION:\n" + conversation_text(state["messages"])
                                              + "SOURCES:\n" + json.dumps(state["sources"])
                                              + "\n\nDRAFT:\n" + state["draft"]
                                              + "\n\nFix these problems in the draft:\n" + problem_list}],
        output_config={"effort": "medium"},
    )
    return {"draft": reply_text(response)}


# 5 Build the graph: write -> check -> (revise) -> end
graph = StateGraph(State)
graph.add_node("write", write_step)
graph.add_node("check", check_step)
graph.add_node("revise", revise_step)
graph.add_edge(START, "write")
graph.add_edge("write", "check")
graph.add_conditional_edges("check", next_step)
graph.add_edge("revise", END)
agent = graph.compile()


# 6 Test (only runs when this file is run directly, not when Chainlit imports it)
if __name__ == "__main__":
    request = "Write a tweet about how to care for someone with Alzheimer's."
    result = agent.invoke({"messages": [{"role": "user", "content": request}], "draft": "", "sources": [], "problems": []})
    print("\nTools used:\n", [source["tool"] + " " + str(source["input"]) for source in result["sources"]])
    print("\nProblems found:\n", result["problems"])
    print("\nFinal:\n", result["draft"])