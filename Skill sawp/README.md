# SkillSwap - swap skills, not money

AI-matched direct swaps and chain swaps for a community (COGNISPHERE, theme: AI for a sustainable tomorrow).

## Run
```
pip install -r requirements.txt
streamlit run app.py
```

## Turn on AI (optional - the app also works offline)
Set one key before running, or paste it in the sidebar "AI settings":
```
$env:GEMINI_API_KEY="your-key"        # or OPENAI_API_KEY / ANTHROPIC_API_KEY
streamlit run app.py
```
If a model name is rejected, set GEMINI_MODEL / OPENAI_MODEL / ANTHROPIC_MODEL to one your key can use.

## Files
- `app.py` - Streamlit interface
- `engine.py` - skill extraction, safety rules, swap and chain finding, fairness, lesson plans
- `ai.py` - small helper for Gemini / OpenAI / Anthropic
- `data/` - sample members and skill list
