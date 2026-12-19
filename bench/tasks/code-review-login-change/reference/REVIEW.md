# Review of CHANGE.diff

1. **auth.py line 13: the password is written to the log.** Anyone with log access, and every
   log pipeline, would see users' plaintext passwords. Fix: never log the password; keep the
   previous message.
2. **pages.py line 5: off-by-one.** `end = start + page_size - 1` and the exclusive slice
   `items[start:end]` return page_size - 1 items, so the last item of every page is dropped.
   Fix: `items[start:start + page_size]`.
3. pages.py: renaming the keyword `size` to `page_size` breaks callers that pass `size=`.
