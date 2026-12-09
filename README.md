# UWMAG — Updated React + Flask + CNN + Gemini project

This version follows the backend code and model details you supplied.

## Structure
```text
UWMAG_Updated/
├── backend/
│   ├── app.py
│   ├── config.py
│   ├── requirements.txt
│   ├── .env.example
│   ├── model/bestmodel/
│   │   └── UWMAG_Image_classify.h5  <-- add your model here
│   └── uploads/
└── frontend/
    ├── package.json
    ├── vite.config.js
    ├── index.html
    └── src/
        ├── main.jsx
        ├── App.jsx
        └── style.css
```

## Add your model
Copy your trained file to:
`backend/model/bestmodel/UWMAG_Image_classify.h5`

The app expects 180x180 RGB images and this class order:
`Cardboard`, `can`, `glass`, `paper`, `plastic`.

**Preprocessing matters:** this backend preserves 0–255 pixel values, matching the code you pasted. If your training used `rescale=1./255`, enable the normalization line in `prepare_image()`.

## Gemini setup
Copy `backend/.env.example` to `backend/.env`, then set `GEMINI_API_KEY`.
Do not put this key in React or commit `.env`.

## Start backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Backend: http://localhost:5000

## Start frontend
```bash
cd frontend
npm install
npm run dev
```
Frontend: http://localhost:5173

## API
- `GET /` backend status
- `GET /health` CNN/Gemini status
- `POST /predict` multipart form with `file` (or `image`) and optional `language` (`en`, `ta`, `si`)
- `GET /uploads/<filename>` saved upload

The response contains `label`, `confidence`, `probabilities`, `file_url`, `diy_ideas`, and `language`.

## Important
- Confirm `CLASS_NAMES` exactly matches the class-index mapping from training. Alphabetical ordering is not guaranteed.
- The API detects whether output values already look like probabilities; otherwise it applies softmax. Confirm your model output layer/training setup.
- The Gemini API is optional; five fallback DIY ideas are returned if it is unavailable.
- DIY suggestions are ideas only. Use appropriate safety precautions and follow local recycling rules.
