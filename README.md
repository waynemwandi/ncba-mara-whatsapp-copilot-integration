# M.A.R.A. (Multi-Agent Response Assistance) FastAPI Middleware

## Overview

This middleware acts as the communication layer between the WhatsApp channel and backend services.
It handles incoming messages, processes requests, and orchestrates responses in real-time.

## Features

- FastAPI-based high-performance API
- Handles WhatsApp webhook requests
- Integrates with Copilot AI/NLP Studio services
- Orchestrates backend workflows
- Lightweight and scalable

## Requirements

- Python 3.9+
- pip

## Installation

git clone REPO_URL
cd REPO_URL
pip install -r requirements.txt

## Running the Application

uvicorn main:app --reload

## Project Structure

- main.py
- requirements.txt

## Usage

- Start the server
- Send requests to the defined endpoints (e.g. /whatsapp)
- Middleware processes and returns responses

## Notes

- Ensure environment variables are configured if required
- Use .env file for secrets and configuration

## License

Internal Use Only
