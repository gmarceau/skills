---
name: plain-comments
description: Rewrite prose, comments and docstrings in plain words. $ARGS gives the scope
---

# Plain comments

`$ARGS` gives the scope: the files or directories whose comments and docstrings
to rewrite. If `$ARGS` is empty, ask which scope, offering a few likely options.

1. Rewrite the comments and docstrings in a concise, precise style inspired by
   the Plain Writing Act of 2010 and ASD-STE100 Simplified Technical English.
   Keep single space after the end of a sentence.
2. Follow the project's comment style (`bd memories`) if one is present
3. Check that only comments changed. In Python, the code must parse the same
   with docstrings removed. Then run the project's checks.
