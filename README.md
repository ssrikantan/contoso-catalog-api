# contoso-catalog-api

Product catalog service for Contoso e-commerce platform.

## Running

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## API

- `GET /` - Service info
- `GET /categories` - List categories
- `GET /products` - List products
- `POST /products` - Create product
