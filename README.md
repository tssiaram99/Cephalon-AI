This is my personal local AI integration project,
Using a locally hosted AI of your choosing via Ollama on Linux.

The current features include:

  1 - Text to speech using PiperTTS
  
      This pipes the AI's response into PiperTTS and outputs to a temporary .wav file that plays the response   
      
  2 - Speech to text using WhisperSTT
  
      - A wake word to start conversation
      - Speech to text for prompting
      - Custom voice commands (these bypass the AI and preform commands directly)

  3 - Automatic microphone detection
  
      - falling back to text input if no mic is detected

  4 - Three operation modes
  
      - Wake word activation
      - Hold to speak
      - Text input

  5 - Animated equalizer when AI is responding

  6 - Custom startup greetings and wake responses

  7 - Three turn rolling context memory
  
      - Stored the last three responses in a .txt file that the AI reviews and updates on each turn
      - This can be cleared at any point manually or via custom voice commands

Future features:

  1 - Hands free operation using the wake word mode
  
      - record_auto.py is currently not being used

  2 - Start up at login 

  3 - More as Ideas flow in
