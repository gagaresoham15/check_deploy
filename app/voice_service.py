import requests
import io
import pygame
import threading
import time

# Configure ElevenLabs
ELEVENLABS_API_KEY = "sk_160e3ef08b65d1dd576a69947b5fe290bf009f543fe3af46"
ELEVENLABS_VOICE_ID = "TRnaQb7q41oL7sV0w6Bu"

# Initialize pygame mixer once
pygame.mixer.init()

def text_to_speech(text, voice_id=ELEVENLABS_VOICE_ID, api_key=ELEVENLABS_API_KEY):
    """Convert text to speech using ElevenLabs API"""
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "Accept": "audio/mpeg",
        "Content-Type": "application/json",
        "xi-api-key": api_key
    }
    data = {
        "text": text,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.5}
    }
    try:
        response = requests.post(url, json=data, headers=headers)
        if response.status_code == 200:
            return response.content
        else:
            print(f"❌ ElevenLabs API Error: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        print(f"❌ Error in text_to_speech: {e}")
        return None


def play_audio(audio_data):
    """Play audio data using pygame mixer"""
    try:
        audio_file = io.BytesIO(audio_data)
        pygame.mixer.music.load(audio_file)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)
    except Exception as e:
        print(f"❌ Error playing audio: {e}")


def speak_text(text):
    """Convert text to speech and play in separate thread"""
    def speak_thread():
        audio_data = text_to_speech(text)
        if audio_data:
            play_audio(audio_data)
    thread = threading.Thread(target=speak_thread)
    thread.daemon = False
    thread.start()
    return thread
