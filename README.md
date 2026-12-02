This is my personal local AI integration project,
Using a locally hosted AI of your choosing via llamaccp on Linux.

The current features include:

  1 - Text to speech using PiperTTS
  
      This pipes the AI's response into PiperTTS and outputs to a temporary .wav file that plays the response   
      
  2 - Speech to text using WhisperSTT
  
      - Speech to text for prompting
      - Custom voice commands (these bypass the AI and preform commands directly)

  3 - Custom wake word activation using OpenWakeWord
  
  4 - Automatic microphone detection
  
      - falling back to text input if no microphone is detected

  5 - Three operation modes
  
      - Wake word activation
      - Hold to speak
      - Text input

  6 - Animated equalizer when AI is responding
  
      - Only in the terminal

  7 - Custom startup greetings and wake responses

  8 - Three turn rolling context memory
  
      - Stored the last three responses in a .txt file that the AI reviews and updates on each turn
      - This can be cleared at any point manually or via custom voice commands
      
  9 - Hands free operation using the wake word mode
  
      - Wake word activation is now hands free
      - The microphone auto calibrates to the rooms noise floor and send the prompt after 1.4 seconds of silence
      
 10 - Start up at login
    
      - Now runs as a systemd service and starts at login
      - llamaccp pre loads the model into memory for a fast first response
      
 11 - Terminal/systemd handoff

      - Clean handoff from the systemd service to the terminal and back again
      
 12 - Live logs for the systemd service
        
      - While the systemd service is running you can run a command to stream the logs to the terminal
      
 13 - Chromeless HTLM UI HUD widget running in Falkon
        
      - Custom HUD in Falkon 
      - Type prompts directly into the HUD
      - Open and close the HUD with voice commands
      - Start and stop systemd service with toggle button
      - Reset memory button
      - Visual feedback for current state (listening, recording, responding, offline)
