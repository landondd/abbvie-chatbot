# Imports
import chainlit as cl
import agent


# 1 New chat: start with an empty conversation and no sources
@cl.on_chat_start
async def start_chat():
    cl.user_session.set("messages", [])
    cl.user_session.set("sources", [])


# 2 Every message: run the agent and show each step as it finishes
@cl.on_message
async def on_message(message):
    # 2.1 Load this chat's memory and add the new message
    messages = cl.user_session.get("messages")
    sources = cl.user_session.get("sources")
    messages.append({"role": "user", "content": message.content})

    state = {"messages": messages, "draft": "", "sources": sources, "problems": []}
    draft = ""
    all_sources = sources

    # 2.2 Run the graph one step at a time
    async for update in agent.agent.astream(state, stream_mode="updates"):

        # Write finished: one box per tool Claude used for this message
        if "write" in update:
            draft = update["write"]["draft"]
            all_sources = update["write"]["sources"]
            for source in all_sources[len(sources):]:
                async with cl.Step(name=source["tool"], type="tool") as step:
                    step.input = source["input"]
                    step.output = str(len(source["result"])) + " results"

        # Check finished: passed, or the list of problems
        if "check" in update:
            problems = update["check"]["problems"]
            async with cl.Step(name="check") as step:
                if problems:
                    step.output = "Problems found:\n- " + "\n- ".join(problems)
                else:
                    step.output = "Passed"

        # Revise finished: the fixed draft replaces the first one
        if "revise" in update:
            draft = update["revise"]["draft"]
            async with cl.Step(name="revise") as step:
                step.output = "Fixed the problems above"

    # 2.3 Send the answer and save the memory for the next message
    await cl.Message(content=draft).send()
    messages.append({"role": "assistant", "content": draft})
    cl.user_session.set("messages", messages)
    cl.user_session.set("sources", all_sources)