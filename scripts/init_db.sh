#!/bin/bash
# Initialize database before starting services

echo "Initializing ARIA database..."

cd backend
python scripts/seed_data.py

echo "Database initialization complete!"
