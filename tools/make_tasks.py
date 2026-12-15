"""Writes tasks/tasks.jsonl. The tasks are written for this repository (none copied from a public benchmark).
Run: python tools/make_tasks.py"""
import json
import pathlib

T = []


def add(id, category, prompt, grader, **kw):
    T.append({"id": id, "category": category, "prompt": prompt, "grader": grader, **kw})


# math: one number at the end
M = "Answer with the final number on the last line."
add("math-01", "math", f"A bakery sells rolls in bags of 6. Mara needs 50 rolls. How many bags must she buy? {M}", "number", answer=9)
add("math-02", "math", f"A train leaves at 14:40 and arrives at 17:05 the same day. How many minutes is the trip? {M}", "number", answer=145)
add("math-03", "math", f"What is 17% of 3,400? {M}", "number", answer=578)
add("math-04", "math", f"A rectangle has a perimeter of 46 cm and a width of 8 cm. What is its area in square cm? {M}", "number", answer=120)
add("math-05", "math", f"Tomas reads 24 pages a day. The book has 410 pages and he has read 98. How many more full days does he need to finish? {M}", "number", answer=13)
add("math-06", "math", f"The sum of three consecutive whole numbers is 156. What is the largest of them? {M}", "number", answer=53)
add("math-07", "math", f"A price of 80 dollars rises by 25% and then falls by 20%. What is the new price in dollars? {M}", "number", answer=80)
add("math-08", "math", f"How many whole numbers from 1 to 100 are divisible by 3 or by 5? {M}", "number", answer=47)

# label: one word from a fixed set
add("label-01", "classify", "Is this review positive, negative or mixed? 'The battery lasts two days, but the screen cracked in a week.' Answer with one word.", "label", labels=["positive", "negative", "mixed"], answer="mixed")
add("label-02", "classify", "Is this review positive, negative or mixed? 'Arrived early, works perfectly, would buy again.' Answer with one word.", "label", labels=["positive", "negative", "mixed"], answer="positive")
add("label-03", "classify", "Which team should get this ticket: billing, shipping or technical? 'I was charged twice for order 5521.' Answer with one word.", "label", labels=["billing", "shipping", "technical"], answer="billing")
add("label-04", "classify", "Which team should get this ticket: billing, shipping or technical? 'The app crashes when I open the settings page.' Answer with one word.", "label", labels=["billing", "shipping", "technical"], answer="technical")
add("label-05", "classify", "Which team should get this ticket: billing, shipping or technical? 'The box came with the wrong address label and went back to the depot.' Answer with one word.", "label", labels=["billing", "shipping", "technical"], answer="shipping")
add("label-06", "classify", "Is this sentence a question, a request or a statement? 'Please send the report by Friday.' Answer with one word.", "label", labels=["question", "request", "statement"], answer="request")
add("label-07", "classify", "Is this a fruit, a vegetable or a grain? 'barley' Answer with one word.", "label", labels=["fruit", "vegetable", "grain"], answer="grain")
add("label-08", "classify", "Is this review positive, negative or mixed? 'Two stars. The soup was cold and the waiter forgot our drinks.' Answer with one word.", "label", labels=["positive", "negative", "mixed"], answer="negative")

# json: pull fields out of text
J = "Reply with one JSON object and nothing else."
add("json-01", "extract", f"From this note, give keys name, city and age (a number): 'Met Ines Rojo today, she is 34 and just moved to Valparaiso.' {J}", "json", answer={"name": "Ines Rojo", "city": "Valparaiso", "age": 34})
add("json-02", "extract", f"From this order, give keys item, quantity (number) and total (number, in dollars): 'Order: 3 x desk lamp at 12.50 each.' {J}", "json", answer={"item": "desk lamp", "quantity": 3, "total": 37.5})
add("json-03", "extract", f"From this message, give keys date (YYYY-MM-DD), time (HH:MM, 24-hour) and room: 'Standup moved to 3:30 PM on March 4, 2027, in room B12.' {J}", "json", answer={"date": "2027-03-04", "time": "15:30", "room": "B12"})
add("json-04", "extract", f"From this listing, give keys title, remote (true or false) and salary_min (number): 'Data analyst, fully remote, pay from 1800 to 2400 USD.' {J}", "json", answer={"title": "Data analyst", "remote": True, "salary_min": 1800})
add("json-05", "extract", f"Give keys colors (a list, in the order mentioned) and count (number): 'The flag uses red, white and blue.' {J}", "json", answer={"colors": ["red", "white", "blue"], "count": 3})
add("json-06", "extract", f"From this receipt line, give keys store, liters (number) and price_per_liter (number): 'Fuel at Norte Gas: 40 liters, 1,250 per liter.' {J}", "json", answer={"store": "Norte Gas", "liters": 40, "price_per_liter": 1250})
add("json-07", "extract", f"Give keys from, to and seats (number): 'Book 2 seats on the bus from Temuco to Puerto Montt.' {J}", "json", answer={"from": "Temuco", "to": "Puerto Montt", "seats": 2})
add("json-08", "extract", f"Give keys language and version: 'The service runs on Python 3.12 behind nginx.' {J}", "json", answer={"language": "Python", "version": "3.12"})

# code: one Python function, checked by asserts
C = "Write only the Python function in one code block."
add("code-01", "code", f"Write a function is_palindrome(s) that returns True if s reads the same backwards, ignoring case and spaces. {C}", "code",
    tests=["assert is_palindrome('Never odd or even')", "assert not is_palindrome('abc')", "assert is_palindrome('')", "assert is_palindrome('A')"])
add("code-02", "code", f"Write a function fizz(n) that returns a list of strings for 1..n: 'Fizz' for multiples of 3, 'Buzz' for multiples of 5, 'FizzBuzz' for both, else the number as a string. {C}", "code",
    tests=["assert fizz(5) == ['1','2','Fizz','4','Buzz']", "assert fizz(15)[-1] == 'FizzBuzz'", "assert fizz(0) == []"])
add("code-03", "code", f"Write a function chunk(items, size) that splits a list into lists of length size (the last may be shorter). {C}", "code",
    tests=["assert chunk([1,2,3,4,5], 2) == [[1,2],[3,4],[5]]", "assert chunk([], 3) == []", "assert chunk([1,2], 5) == [[1,2]]"])
add("code-04", "code", f"Write a function word_count(text) that returns a dict from each lowercase word to how many times it appears. Words are separated by spaces; strip the characters .,!? from each word. {C}", "code",
    tests=["assert word_count('The cat. The hat!') == {'the': 2, 'cat': 1, 'hat': 1}", "assert word_count('') == {}"])
add("code-05", "code", f"Write a function second_largest(nums) that returns the second largest distinct number in the list, or None if there is none. {C}", "code",
    tests=["assert second_largest([3, 1, 4, 4, 2]) == 3", "assert second_largest([7]) is None", "assert second_largest([5, 5]) is None", "assert second_largest([-1, -2]) == -2"])
add("code-06", "code", f"Write a function roman(n) that converts a whole number from 1 to 3999 to Roman numerals. {C}", "code",
    tests=["assert roman(4) == 'IV'", "assert roman(1994) == 'MCMXCIV'", "assert roman(3999) == 'MMMCMXCIX'", "assert roman(58) == 'LVIII'"])
add("code-07", "code", f"Write a function merge_ranges(ranges) that takes a list of (start, end) pairs and returns them merged where they overlap or touch, sorted by start, as a list of tuples. {C}", "code",
    tests=["assert merge_ranges([(1,3),(2,6),(8,10)]) == [(1,6),(8,10)]", "assert merge_ranges([(5,7),(1,5)]) == [(1,7)]", "assert merge_ranges([]) == []"])
add("code-08", "code", f"Write a function caesar(text, k) that shifts each letter k places in the alphabet, keeping case, and leaves other characters unchanged. {C}", "code",
    tests=["assert caesar('abc', 1) == 'bcd'", "assert caesar('Zz!', 2) == 'Bb!'", "assert caesar('Hello', -1) == 'Gdkkn'"])

# checks: follow the format exactly
add("fmt-01", "format", "List three uses for a paper clip. Write exactly 3 lines, each starting with '- ', and nothing else.", "checks",
    checks=[["lines", 3], ["every_line_starts", "- "]])
add("fmt-02", "format", "Describe the sea in one sentence of at most 12 words, all in capital letters.", "checks",
    checks=[["max_words", 12], ["upper", True]])
add("fmt-03", "format", "Name a planet. Reply with only the name, one word, no punctuation.", "checks",
    checks=[["regex", r"\A\s*(Mercury|Venus|Earth|Mars|Jupiter|Saturn|Uranus|Neptune)\s*\Z"]])
add("fmt-04", "format", "Write a two-line rhyme about rain. Do not use the word 'wet'.", "checks",
    checks=[["lines", 2], ["not_contains", "wet"]])
add("fmt-05", "format", "Give a one-line title for a story about a lighthouse keeper. It must contain the word 'lamp' and be at most 8 words.", "checks",
    checks=[["lines", 1], ["contains", "lamp"], ["max_words", 8]])
add("fmt-06", "format", "Write the numbers one to five as words, each on its own line, numbered '1.' to '5.'.", "checks",
    checks=[["lines", 5], ["regex", r"(?i)^\s*1\.\s*one"], ["regex", r"(?i)^\s*5\.\s*five"]])
add("fmt-07", "format", "Explain what a compiler does in at most 25 words. End your answer with the word DONE.", "checks",
    checks=[["max_words", 25], ["regex", r"DONE\W*\Z"]])
add("fmt-08", "format", "Reply with a valid email address for a made-up person at example.com and nothing else.", "checks",
    checks=[["regex", r"\A\s*[A-Za-z0-9._%+-]+@example\.com\s*\Z"]])

out = pathlib.Path(__file__).resolve().parent.parent / "tasks" / "tasks.jsonl"
out.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in T), encoding="utf-8")
print(f"wrote {len(T)} tasks to {out}")
