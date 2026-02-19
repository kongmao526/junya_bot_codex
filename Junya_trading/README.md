# Junya Trading Bot

## Quick Start

1. Create virtual environment:

```bash
python -m venv venv
source venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Configure env:

```bash
cp .env.example .env
# edit .env
```

4. Run trading loop:

```bash
python main.py --mode trade
```

5. Run streamlit UI:

```bash
streamlit run ui/app.py
```

6. Run telegram command bot only:

```bash
python main.py --mode telegram
```
