# One sound effect: generates via ElevenLabs API, or falls back to offline Python DSP synthesis if network/API is unreachable.
# Usage: python sfx.py FILM_DIR name seconds "prompt, no music" [--gain_db -16]
import http.client, json, os, sys, time, urllib.request
import numpy as np

film = sys.argv[1]
name = sys.argv[2]
dur = float(sys.argv[3])
text = sys.argv[4]

os.makedirs(f'{film}/audio/sfx', exist_ok=True)
out_path = f'{film}/audio/sfx/{name}.mp3'

# 1. Primary Route: ElevenLabs Sound Generation API
api_key = os.environ.get('ELEVENLABS_API_KEY')
success = False

if api_key:
    try:
        body = json.dumps({'text': text, 'duration_seconds': dur, 'prompt_influence': 0.5}).encode()
        r = urllib.request.Request('https://api.elevenlabs.io/v1/sound-generation?output_format=mp3_44100_192',
                                   data=body,
                                   headers={'xi-api-key': api_key, 'Content-Type': 'application/json'})
        for attempt in range(3):
            try:
                data = urllib.request.urlopen(r, timeout=60).read()
                open(out_path, 'wb').write(data)
                print(f'[ElevenLabs] Generated {name} ({dur}s)')
                success = True
                break
            except (http.client.IncompleteRead, OSError, urllib.error.HTTPError) as e:
                print(f'[ElevenLabs retry] {name}: {type(e).__name__}')
                time.sleep(2)
    except Exception as e:
        print(f'[ElevenLabs failed] {e}. Falling back to offline synthesis...')

# 2. Fallback Route: Offline Procedural Sound Synthesizer
if not success:
    print(f'[Fallback] Synthesizing {name} offline via procedural DSP...')
    try:
        import sfx_offline
        # Pick the best matching generator from offline library
        fn = None
        lower_name = name.lower()
        lower_text = text.lower()
        for k in sfx_offline.LIB.keys():
            if k in lower_name or k in lower_text:
                fn = sfx_offline.LIB[k]['fn']
                break
        if fn is None:
            # Default fallbacks based on common descriptors
            if any(w in lower_text for w in ['whoosh', 'swish', 'fly', 'transition', 'pass']):
                fn = sfx_offline.LIB['whoosh']['fn']
            elif any(w in lower_text for w in ['ding', 'bell', 'chime', 'ring']):
                fn = sfx_offline.LIB['ding']['fn']
            elif any(w in lower_text for w in ['click', 'tick', 'snap']):
                fn = sfx_offline.LIB['tick']['fn']
            elif any(w in lower_text for w in ['thud', 'hit', 'drop', 'impact', 'crash']):
                fn = sfx_offline.LIB['impact']['fn']
            elif any(w in lower_text for w in ['rumble', 'drone', 'hum', 'space']):
                fn = sfx_offline.LIB['hum']['fn']
            else:
                fn = sfx_offline.LIB['pop']['fn']
        
        # Synthesize audio array
        clip = fn(dur=dur)
        # Write to WAV then convert to MP3 via ffmpeg, or write WAV directly
        wav_path = f'{film}/audio/sfx/{name}.wav'
        sfx_offline.write_wav(wav_path, clip)
        # Convert to mp3 if ffmpeg is available
        import subprocess
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav_path, '-b:a', '192k', out_path], check=True)
        if os.path.exists(wav_path):
            os.remove(wav_path)
        print(f'[Offline] Generated {name}.mp3 using {fn.__name__}')
        success = True
    except Exception as e:
        print(f'[Offline synthesis failed] {e}')
        # Last-resort fallback: generate 0.2s gentle blip
        sample_rate = 44100
        t = np.linspace(0, min(dur, 0.3), int(sample_rate * min(dur, 0.3)), endpoint=False)
        tone = 0.3 * np.sin(2 * np.pi * 440 * t) * np.exp(-t / 0.05)
        stereo = np.column_stack((tone, tone))
        import wave
        with wave.open(f'{film}/audio/sfx/{name}.wav', 'wb') as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(sample_rate)
            w.writeframes((stereo * 32767).astype('<i2').tobytes())
        import subprocess
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'{film}/audio/sfx/{name}.wav', '-b:a', '192k', out_path], check=True)
        if os.path.exists(f'{film}/audio/sfx/{name}.wav'):
            os.remove(f'{film}/audio/sfx/{name}.wav')
        print(f'[Emergency Fallback] Created minimalist tone for {name}')
