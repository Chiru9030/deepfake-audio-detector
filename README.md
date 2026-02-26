# Deepfake Audio Detector

A Machine Learning pipeline for detecting synthesized, AI-generated voices.

## Architecture
Deepfake audio engines (like ElevenLabs or VITS models) often produce acoustic artifacts—specifically over-smoothed phase data and unnatural frequency distributions. 

This script mathematically extracts **Mel-Frequency Cepstral Coefficients (MFCCs)** from the audio to analyze the spectral envelope. A Multi-Layer Perceptron (MLP) Neural Network is then trained to classify whether the variance in these frequency bands falls within the natural human acoustic range or maps to synthetic TTS artifacts.

## Usage
```bash
pip install -r requirements.txt
python detector.py
```
