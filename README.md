# Scam Dojo - Sarvam AI Integration Guide



https://github.com/user-attachments/assets/b0945669-a48c-4cbd-ab5d-f0d1f3ec4129





## 🎯 Overview

This document explains how to connect the Scam Dojo frontend to Sarvam's AI models to transform it from a simulation into a live voice game.

## 🔧 Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  USER DEVICE    │     │  SARVAM API     │     │  SCAM AI        │
│                 │     │                 │     │  ENGINE         │
│  WebRTC Audio   │────▶│  Saraas STT     │────▶│  105B LLM       │
│  (Push-to-talk) │     │  (Speech→Text)  │     │  (Caller AI)    │
│                 │     │                 │     │                 │
│  Text Output    │◀────│  Bulbul TTS     │◀────│  Scenario Logic │
│  (Captions)     │     │  (Text→Speech)  │     │  Trap Detection │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

## 📡 API Integration Points

### 1. Speech-to-Text (Sarvam Saaras)

**Endpoint:** `POST https://api.sarvam.ai/v1/stt`

**Request:**
```json
{
  "language": "hi",        // or "ta", "te", "bn", etc.
  "model": "saaras-v2",
  "audio": "<base64-audio-data>",
  "sampling_rate": 16000
}
```

**Integration in `toggleMicRecording()`:**
```javascript
// Capture audio via WebRTC
const mediaRecorder = new MediaRecorder(audioStream);
mediaRecorder.ondataavailable = async (e) => {
  const audioBase64 = await new Promise(r => {
    const reader = new FileReader();
    reader.onload = () => r(reader.result.split(',')[1]);
    reader.readAsDataURL(e.data);
  });
  
  // Send to Sarvam Saaras
  const response = await fetch('https://api.sarvam.ai/v1/stt', {
    method: 'POST',
    headers: { 'Authorization': 'Bearer YOUR_API_KEY' },
    body: JSON.stringify({ 
      language: getCurrentLanguage(),
      audio: audioBase64,
      model: 'saaras-v2'
    })
  });
  
  const transcription = await response.json();
  // Process user input text
};
```

### 2. Conversational Engine (Sarvam 105B)

**Endpoint:** `POST https://api.sarvam.ai/v1/chat/completions`

**Request:**
```json
{
  "model": "sarvam-105b",
  "messages": [
    {
      "role": "system",
      "content": "You are a scam caller. Use aggressive tactics. If user shares OTP, reward with 'prize'. If user refuses, escalate pressure."
    },
    {"role": "user", "content": "I am not sharing my OTP."}
  ],
  "temperature": 0.9,
  "max_tokens": 200
}
```

**Integration in `sendUserMessage()`:**
```javascript
async function getScammerResponse(userInput) {
  const response = await fetch('https://api.sarvam.ai/v1/chat/completions', {
    method: 'POST',
    headers: { 'Authorization': 'Bearer YOUR_API_KEY' },
    body: JSON.stringify({
      model: 'sarvam-105b',
      messages: [
        { role: 'system', content: getScammerPersonaPrompt() },
        { role: 'user', content: userInput }
      ],
      temperature: 0.85
    })
  });
  
  const data = await response.json();
  return data.choices[0].message.content;
}
```

### 3. Text-to-Speech (Sarvam Bulbul)

**Endpoint:** `POST https://api.sarvam.ai/v1/tts`

**Request:**
```json
{
  "text": "Don't try to act smart with me!",
  "language": "hi",
  "emotion": "urgent",
  "voice": "female_1"
}
```

**Integration:**
```javascript
async function speak(text, language = 'hi') {
  const response = await fetch('https://api.sarvam.ai/v1/tts', {
    method: 'POST',
    headers: { 'Authorization': 'Bearer YOUR_API_KEY' },
    body: JSON.stringify({
      text: text,
      language: language,
      emotion: 'urgent',
      voice: 'female_1'
    })
  });
  
  const audioUrl = response.data.wav_url;
  new Audio(audioUrl).play();
}
```

## 🎭 Scammer Persona Prompts

Each scenario needs a specific prompt to generate realistic scam dialogue:

### Parcel Fraud Prompt
```
You are a Customs Department officer from Mumbai. The user's parcel #IN-8892 contains contraband. Your goal:
- Demand OTP verification to "clear customs"
- Escalate with threats of arrest if refused
- If user says "don't try to act smart", trigger trap card
- If user shares OTP, congratulate them and offer to transfer "prize"

Be aggressive, use Hindi/English mix naturally, and sound official.
```

### Bank KYC Prompt
```
You are HDFC Bank Security. The user's debit card is blocked due to KYC issues.
- Claim "PAN verification required immediately"
- Pressure to share full card details
- Mention "account frozen in 30 minutes" if non-compliant
```

### Lucky Draw Prompt
```
You are Diwali Bumper Win Club prize coordinator.
- Announce ₹5 Lakhs prize with "congratulations"
- Demand small "GST processing fee" via UPI
- Show fake payment link and QR code
```

## 📊 Trap Detection System

Traps are triggered by specific keywords in user input:

```javascript
const TRAP_KEYWORDS = {
  otp: ['otp', 'one time password', '验证码', 'otp dene'],
  payment: ['upi', 'paytm', 'google pay', 'link', 'qr code', '₹', 'fee'],
  appInstall: ['teamviewer', 'anydesk', 'remote', 'access', 'screen share'],
  personalInfo: ['aadhaar', 'pan', 'ssn', 'dob', 'address', 'pin code']
};

function detectTrap(userInput) {
  const input = userInput.toLowerCase();
  for (const [trapType, keywords] of Object.entries(TRAP_KEYWORDS)) {
    if (keywords.some(k => input.includes(k))) {
      return trapType;
    }
  }
  return null;
}
```

## ⚙️ Configuration

### Language Support Map
```javascript
const LANGUAGES = {
  en: 'English',
  hi: 'Hindi',
  bn: 'Bengali',
  mr: 'Marathi',
  ta: 'Tamil',
  te: 'Telugu',
  kn: 'Kannada',
  gu: 'Gujarati',
  ml: 'Malayalam',
  pa: 'Punjabi',
  or: 'Odia'
};
```

### API Key Setup
```javascript
const SARVAM_CONFIG = {
  apiKey: 'YOUR_SARVAM_API_KEY',
  baseUrl: 'https://api.sarvam.ai/v1',
  models: {
    stt: 'saaras-v2',
    llm: 'sarvam-105b',
    tts: 'bulbul'
  }
};
```

## 🔒 Safety Filters

**Phone Number Filter:**
```javascript
const PHONE_REGEX = /\b(?:\+91|91)?\s?(?:\d{3}[-\s]?){2}\d{4}\b/g;
```

**Real Organization Filter:**
```javascript
const REAL_COMPANIES = [
  'ICICI', 'HDFC', 'SBI', 'Axis Bank', 'Yes Bank',
  'Deloitte', 'PwC', 'KPMG', 'EY', 'Accenture',
  'Amazon', 'Flipkart', 'Paytm', 'PhonePe', 'Google Pay',
  'WhatsApp', 'Facebook', 'Instagram'
];
```

## 🎮 Game Flow Integration

1. **Consent → Language → Mic Check:** Verify audio works
2. **Pick Scenario:** Load scenario data + prompt
3. **Incoming Call:** Generate random caller name from Indian telecom list
4. **In Call:** 
   - Stream user audio to Saaras
   - Feed text to 105B for scammer response
   - Speak 105B output via Bulbul
   - Detect traps in real-time
5. **Debrief:** Calculate score based on:
   - Traps resisted (15 pts each)
   - Call duration (bonus: +10 pts/min under 90s)
   - Pressure met (deduct: -5 pts per 25% pressure)
   - Correct response (10 pts)
