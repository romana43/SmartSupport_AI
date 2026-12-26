# SmartSupport AI — validation update
1. Stop Streamlit (Ctrl+C).
2. Extract this ZIP's contents directly into D:\AI\SmartSupport_AI.
3. Replace files when prompted. No dependencies or database reset are needed.
4. Run:
   .\.venv\Scripts\python.exe -m pytest -q
   .\.venv\Scripts\python.exe -m streamlit run app.py
5. Open http://localhost:8501 in Chrome. Start a new case (older completed case checkpoints are unchanged).
6. Try order 1001 and "i purchesed i phone i want my money back". Expected: product mismatch, pending verification, no approval or refund, clarification outbox.
7. Try order 1001 and "Mere headphones toot gaye hain. Mujhe paise wapis chahiye." Expected: a human approval is required. Demo fallback supports this limited phrase; a configured cloud model is needed for broader natural-language understanding.

See docs/VALIDATION_UPDATE.md for constraints and verified tests.
