# Sample interaction (for evaluators)

This is a real transcript captured locally on a CPU laptop (no GPU), using:
- ASR: faster-whisper `base` (int8, CPU)
- LLM: Groq `llama-3.1-8b-instant`
- TTS: Edge TTS `en-US-AriaNeural`

If your mic does not work in the demo environment, you can paste these user
turns into the text fallback box to reproduce the conversation.

---

**Coach (intro):**
> Hi! I'm Coach, your mock-interview partner. Which area would you like to
> practise today — data structures and algorithms, system design, behavioural,
> or a mix?

**User:**
> Let's do data structures and algorithms.

**Coach:**
> Great choice. Here's your first question: given an array of integers,
> describe how you would find two numbers that add up to a given target.
> Walk me through your approach.

**User:**
> I would use a hash map. I iterate through the array, and for each number
> I check if the target minus that number is already in the map. If yes, I
> return both indices. If no, I add the current number to the map.

**Coach:**
> Solid answer. You correctly identified the optimal approach and explained
> the lookup logic clearly. What you missed: stating the time and space
> complexity, which is O of N for both. Score: eight out of ten.
> Follow-up: what would change if the array were sorted?

---

## Why this exchange shows the assistant is grounded

- The coach stayed on the chosen topic (DSA) for the whole session.
- It asked one question, waited, then graded.
- Replies are short and spoken-friendly (no markdown, no code blocks).
- It scored honestly and probed deeper rather than moving on blindly.

If you ask the coach about the weather or to write you an essay, it will
politely refuse and steer you back to the interview - this is the "narrow,
grounded use case" the assignment asks for.
