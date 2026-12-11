---
name: plain-comments
description: Rewrite comments and docstrings in plain words, leaving the code alone. Use when asked to "plain-comments" files or to make comments plainer.
---

# Plain comments

1. Rewrite the comments and docstrings of the named files with the
   `avoid-ai-writing` skill. Leave the code as it is.
2. Follow the project's comment style (`bd memories`). If each step has a
   comment, keep it and make it plainer.
3. Show the user a few rewritten comments first and ask if the tone is right.
4. Check that only comments changed. In Python, the code must parse the same
   with docstrings removed. Then run the project's checks.
