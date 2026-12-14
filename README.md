# CareCall

**A voice-based health information assistant prototype**

CareCall is a personal educational project exploring how voice-based AI systems can provide structured, accessible health information through guided conversations.

## Project Overview

CareCall currently focuses on five categories:

- Fever
- Cuts and wounds
- Headache
- Stomach discomfort
- Common cold

The system uses guided conversations to collect relevant information, interpret user responses, ask clarifying questions when needed, and provide rule-based guidance.

## Current Features

- Guided, category-specific conversations
- Follow-up questions and clarification handling
- Celsius and Fahrenheit interpretation
- Rule-based guidance and urgency assessment
- Emergency warning phrase detection and interruption
- FastAPI backend
- Twilio voice integration components (development stage)

## Technology Stack

- Python
- FastAPI
- Uvicorn
- Pytest
- Twilio Voice (integration in development)

## Development Status

CareCall is currently a locally developed prototype.

- Backend development and integration work are ongoing.
- Automated tests have been run locally, with 108 tests passing in the latest recorded test run.
- Real Twilio phone-call integration and testing are still pending.
- The project has not been deployed publicly.

## Project Files

The ZIP archive in this repository contains the Python source code, automated tests, README, and project configuration files.

## Important Disclaimer

CareCall is an educational prototype, not a clinically validated medical system. It does not provide medical diagnosis or replace qualified healthcare professionals, emergency services, or professional medical advice.

## Future Development

- Further testing and debugging
- Improving conversation handling
- Completing and testing Twilio voice integration
- Refining safety and guidance logic
