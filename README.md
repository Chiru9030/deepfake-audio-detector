# Deepfake Audio Detector

A Machine Learning model using scikit-learn (MLP) to detect and classify synthetic AI-generated audio (deepfakes) versus authentic human voices.

## 📖 Complete Brief
This project addresses the growing threat of AI voice-cloning in social engineering and fraud. It uses a Multi-Layer Perceptron (MLP) Artificial Neural Network to analyze the acoustic features of an audio sample. Using Mel-frequency cepstral coefficients (MFCCs)—which represent the short-term power spectrum of a sound—the model looks for artifacts often left behind by AI synthesis, such as over-smoothing or unnatural lack of pitch variance. The current repository contains a proof-of-concept MVP that synthesizes training data, trains the model, and runs a live inference test to classify a sample as either "Authentic Human" or "AI Generated."

## ✨ Features
- **Neural Network Architecture:** Uses `sklearn`'s Multi-Layer Perceptron Classifier.
- **Acoustic Feature Analysis:** Mentions MFCC extraction strategies for distinguishing natural vs. synthetic audio patterns.
- **Self-Contained MVP:** Automatically generates dummy synthetic and human audio profiles, trains the model, and outputs a confidence score for a test sample without requiring heavy external datasets.

## 🛠 Prerequisites
- Python 3.x
- `numpy`
- `scikit-learn`

## 🚀 How to Run

1. **Navigate to the application directory:**
   ```bash
   cd ./deepfake-audio-detector/
   ```

2. **Install dependencies:**
   Ensure you have the required science libraries installed.
   ```bash
   pip3 install -r requirements.txt
   ```

3. **Run the detector model:**
   ```bash
   python3 detector.py
   ```

4. **Expected Output:**
   The script will log its initialization, training of the MLP model on 1000 synthesized voice profiles, and then execute an inference on a new audio sample.
   ```text
   [*] Initializing Deepfake Audio Detection Model...
   [*] Training Multi-Layer Perceptron (MLP) on acoustic features...
   [*] Performing inference on new audio sample...
   [!] Analysis Complete: AI GENERATED (DEEPFAKE)
       Confidence: 99.85%
   ```
