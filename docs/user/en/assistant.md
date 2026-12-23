# Asking the assistant

The assistant answers questions about your own data in ordinary sentences: how
your running went this month, what you ate yesterday, whether your weight is
moving. It reads the same figures the other screens show, and under every answer
it lists what it read.

You do not need it. Every other screen works without it, and until you choose a
model this screen only tells you where to choose one.

![The Assistant screen](../../images/assistant-en.png)

## Before you start

The assistant needs a model, which is the program that writes the answers. You
choose one in **Settings**, in the **Assistant** panel, and there are two kinds
(see [Settings](settings.md#choosing-a-model-for-the-assistant)):

- **A local model**, which runs on your own computer through a program you
  install separately, such as Ollama. Your questions stay on your computer.
- **Claude**, a paid service of the company Anthropic, on the internet. It needs
  an API key — a password for programs — from your Anthropic account, and your
  questions are sent there.

The same local model can also read a photograph of a meal in the diary, if it
can see pictures and runs on this computer (see
[Reading a meal from a photograph](nutrition.md#reading-a-meal-from-a-photograph)).
Claude is never used for that.

## Asking a question

1. Open **Assistant** in the menu on the left. The **Conversation** panel says
   which model is answering.
2. Type your question in the **Question** field.
3. Press **Ask**, or Ctrl+Enter. The button reads **Answering…** while the model
   works; a local model can take a minute, and much longer the first time it is
   used, while it loads.
4. The answer appears under your question. Ask the next question in the same
   field: the assistant remembers what was said earlier in the conversation.

## What is under each answer

A line such as **1 tool call** is under every answer that needed your data. Click
it to see what the assistant read: the name of each function it called, such as
`weight_trend` or `nutrition_day`, and what it asked for. This is how you can
check where a figure came from.

A call marked **refused** is one the application turned down, for example a
question about a day in the wrong format. The model sees the refusal and usually
corrects itself in the same answer.

## When an answer stops early

- **The answer stopped at its length limit.** The model wrote more than one
  answer may hold. Ask for less at once.
- **The model declined to answer this.** The model itself refused.
- **The assistant stopped after 8 requests without finishing.** It kept reading
  without coming to an answer. Ask a narrower question: one week rather than a
  year, one meal rather than a month.

## The conversation is not kept

The conversation lives only in the running application. Closing the application,
or choosing another model in Settings, ends it, and nothing of it is written to
disk — not into the database, not into a backup, not into an export. **New
conversation** starts again at any time.

## What it will not do

- **Invent an energy or nutrient figure.** Every calorie and gram it states comes
  from your diary or your products. A dish that is in neither is offered as a
  list of candidates or a question, and an entry it adds as a guess is marked "to
  confirm" in the diary until you accept or correct it.
- **Give medical advice.** For pain, an injury or a reading that worries you, it
  tells you to see a doctor.
- **Fill in missing data.** When there are too few days or sessions to say
  anything, it says so.
- **Suggest eating less than your own targets**, unless you ask to change them.

These rules are part of the application, not only of the instructions given to
the model, so a model that ignores its instructions still cannot write a made-up
figure into your diary.

## Where your questions go

With a local model on this computer, nowhere. With Claude, your questions, the
conversation so far and every figure the assistant read to answer them are sent
to Anthropic — but never a GPS position, because none of the functions the
assistant can call returns one. See
[Your privacy](privacy.md#the-assistant).
