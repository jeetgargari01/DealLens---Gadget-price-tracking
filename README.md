# Gadget Price Checker

## Run it
1. Install Python 3.10 or newer from python.org (on Windows, tick "Add Python to PATH").
2. Unzip this folder. Open a terminal inside the `price-checker` folder.
3. Run: `python -m pip install -r requirements.txt` (use `python3` on Mac or Linux).
4. Get a key at https://agent.tinyfish.ai/api-keys
5. Run: `python -m streamlit run app.py`
6. Your browser opens. Paste the key in the left panel, type a gadget, press Compare prices.

## What each file does
- `app.py`: the screen you see.
- `tinyfish.py`: sends the robot browser to the four shops (the prompt is here).
- `logic.py`: checks it is the right product and does the price maths.

## How it works
You type a gadget. Search finds a page on each shop. Four TinyFish agents open the pages
and read price and offers. Python rejects wrong products and picks the cheapest.

## If something goes wrong
- "BLOCKED": the shop showed a CAPTCHA. Try again later.
- 401 error: the key is wrong. 402 or billing error: check your TinyFish wallet.
- "NO_EXACT_MATCH": check the colour name matches the maker's name.

## Limits
Always confirm the price on the shop page before paying.
