# .bashrc

# Source global definitions
if [ -f /etc/bashrc ]; then
    . /etc/bashrc
fi

# User specific environment
if ! [[ "$PATH" =~ "$HOME/.local/bin:$HOME/bin:" ]]; then
    PATH="$HOME/.local/bin:$HOME/bin:$PATH"
fi
export PATH

# Uncomment the following line if you don't like systemctl's auto-paging feature:
# export SYSTEMD_PAGER=

# User specific aliases and functions
if [ -d ~/.bashrc.d ]; then
    for rc in ~/.bashrc.d/*; do
        if [ -f "$rc" ]; then
            . "$rc"
        fi
    done
fi
unset rc
alias fastfetch='/usr/bin/fastfetch'
alias atlas='systemctl --user stop atlas.service; pkill -f "CephalonAI/wakeword/listen.py" 2>/dev/null; sleep 0.5; sg input -c "~/CephalonAI/wakeword/.venv/bin/python ~/CephalonAI/wakeword/listen.py"; systemctl --user start atlas.service'
alias vcreset='echo "No prior context." > ~/ollama_summary.txt && echo "🧹 Voice chat context reset."'
alias vcsum='echo -e "🧠 Current Context Summary:\n" && cat ~/ollama_summary.txt'
alias atlas-start='systemctl --user start atlas.service'
alias atlas-stop='systemctl --user stop atlas.service'
alias atlas-restart='systemctl --user restart atlas.service'
alias atlas-logs='journalctl --user -u atlas.service -f'

if [[ $- == *i* ]] && [ -z "$NO_FASTFETCH" ]; then
    fastfetch
fi

export OLLAMA_API_BASE=http://127.0.0.1:11434
export OLLAMA_VULKAN=1
export OLLAMA_IGPU_ENABLE=1
eval "$(uv generate-shell-completion bash)"

atlas-ui() {
    export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
    export WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-0}"
    export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=${XDG_RUNTIME_DIR}/bus}"

    if ! ~/CephalonAI/wakeword/.venv/bin/python -c "import socket; s=socket.socket(); exit(0 if s.connect_ex(('127.0.0.1',8765))==0 else 1)" 2>/dev/null; then
        /usr/bin/systemd-run --user --collect --quiet ~/CephalonAI/wakeword/.venv/bin/python ~/CephalonAI/cephalon_ui.py
        sleep 0.6
    fi

    local BOOT_URL="data:text/html,<title>CEPHALON HUD</title><script>location.replace('http://127.0.0.1:8765')</script>"
    /usr/bin/systemd-run --user --collect --quiet flatpak run org.kde.falkon --profile=cephalon --no-remote "$BOOT_URL"

    # Reload Krohnkite once Falkon's window title settles
    (
        sleep 1.2
        kwriteconfig6 --file kwinrc --group Plugins --key krohnkiteEnabled false
        busctl --user call org.kde.KWin /KWin org.kde.KWin reconfigure >/dev/null 2>&1
        sleep 0.2
        kwriteconfig6 --file kwinrc --group Plugins --key krohnkiteEnabled true
        busctl --user call org.kde.KWin /KWin org.kde.KWin reconfigure >/dev/null 2>&1
    ) &
    disown
}

cephalonvc() {
    local WHISPER_MODEL="$HOME/whisper-models/ggml-base.en.bin"
    local PIPER_MODEL="$HOME/.local/share/piper-voices/vasco.onnx"
    local SUMMARY_FILE="$HOME/ollama_summary.txt"
    local TMP_WAV="/tmp/voicechat_in.wav"

    # Initialize summary file if missing
    [ ! -f "$SUMMARY_FILE" ] && echo "No prior context yet." > "$SUMMARY_FILE"

    if ! pgrep -x "ollama" > /dev/null; then
        echo "Starting Ollama background service..."
        systemctl --user start ollama.service > /dev/null 2>&1
        sleep 2
    fi

    local OLLAMA_MODEL="cephalon"
    local PROMPT=""

    if [ "$1" == "--text" ]; then
        PROMPT="${*:2}"
    else
        OLLAMA_MODEL="${1:-cephalon}"
        python3 -c 'import json; json.dump({"state":"recording","msg":"Listening..."}, open("/tmp/cephalon_state.json","w"))'
        sg input -c "'$HOME/CephalonAI/wakeword/.venv/bin/python' '$HOME/CephalonAI/ptt_record.py' '$TMP_WAV' '$2'" || return 1

        echo "📝 Transcribing..."
        PROMPT=$(whisper-cli -m "$WHISPER_MODEL" -f "$TMP_WAV" -nt 2>/dev/null | tr '\n' ' ' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
        rm -f "$TMP_WAV"

        if [ -z "$PROMPT" ] || [[ "$PROMPT" == *"[BLANK_AUDIO]"* ]]; then
            echo "❌ No speech detected."
            return 1
        fi
    fi

    echo "🗣️ You: $PROMPT"

    # Normalize prompt to lowercase without trailing punctuation for command matching
    local CMD_CLEAN
    CMD_CLEAN=$(echo "$PROMPT" | tr '[:upper:]' '[:lower:]' | sed 's/[.,!?]//g; s/^[[:space:]]*//;s/[[:space:]]*$//')
    local RESPONSE=""

    case "$CMD_CLEAN" in
        *"reset memory"*|*"clear memory"*|*"forget everything"*|*"new topic"*)
            echo "No prior context yet." > "$SUMMARY_FILE"
            RESPONSE="Memory banks cleared, Operator. Starting a fresh session."
            ;;

        *"mute volume"*|*"mute audio"*)
            wpctl set-mute @DEFAULT_AUDIO_SINK@ 1
            RESPONSE="Audio muted."
            ;;

        *"unmute volume"*|*"unmute audio"*)
            wpctl set-mute @DEFAULT_AUDIO_SINK@ 0
            RESPONSE="Audio restored."
            ;;

        *"volume up"*|*"turn it up"*)
            wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 10%+
            RESPONSE="Volume increased."
            ;;

        *"volume down"*|*"turn it down"*)
            wpctl set-volume @DEFAULT_AUDIO_SINK@ 10%-
            RESPONSE="Volume decreased."
            ;;

        *"take a screenshot"*|*"screenshot"*)
            nohup spectacle -f >/dev/null 2>&1 &
            RESPONSE="Screenshot captured."
            ;;

        *"search youtube for "*|*"youtube search "*|*"search on youtube for "*)
            local QUERY
            QUERY=$(echo "$CMD_CLEAN" | sed -E 's/^.*(search youtube for|youtube search|search on youtube for)[[:space:]]+//')
            if [ -n "$QUERY" ]; then
                local ENCODED YT_HOST YT_PATH
                ENCODED=$(python3 -c "import urllib.parse, sys; print(urllib.parse.quote_plus(sys.argv[1]))" "$QUERY")
                YT_HOST="://youtube.com"
                YT_PATH="results?search_query=${ENCODED}"
                nohup xdg-open "https://${YT_HOST}/${YT_PATH}" >/dev/null 2>&1 &
                RESPONSE="Searching YouTube for $QUERY."
            fi
            ;;

        *"search for "*|*"search duckduckgo for "*|*"duckduckgo "*|*"look up "*)
            local QUERY
            QUERY=$(echo "$CMD_CLEAN" | sed -E 's/^.*(search duckduckgo for|search for|duckduckgo|look up)[[:space:]]+//')
            if [ -n "$QUERY" ]; then
                local ENCODED DDG_HOST DDG_PATH
                ENCODED=$(python3 -c "import urllib.parse, sys; print(urllib.parse.quote_plus(sys.argv[1]))" "$QUERY")
                DDG_HOST="duckduckgo.com"
                DDG_PATH="?q=${ENCODED}"
                nohup xdg-open "https://${DDG_HOST}/${DDG_PATH}" >/dev/null 2>&1 &
                RESPONSE="Searching DuckDuckGo for $QUERY."
            fi
            ;;

        *"open browser"*|*"launch browser"*)
            nohup xdg-open "https://duckduckgo.com/" >/dev/null 2>&1 &
            RESPONSE="Opening your browser now."
            ;;

        *"open youtube"*|*"launch youtube"*)
            nohup xdg-open "https://www.youtube.com/" >/dev/null 2>&1 &
            RESPONSE="Opening YouTube now."
            ;;

        *"open hud"*|*"show hud"*|*"open the hud"*|*"show the hud"*|*"open interface"*)
            atlas-ui
            RESPONSE="Opening Cephalon Interface."
            ;;

        *"close hud"*|*"hide hud"*|*"close the hud"*|*"hide the hud"*|*"close interface"*)
            pkill -f "profile=cephalon" >/dev/null 2>&1
            RESPONSE="Closing Cephalon Interface."
            ;;

        *"open terminal"*)
            nohup konsole >/dev/null 2>&1 &
            RESPONSE="Launching a new terminal window."
            ;;

        *"open steam"*|*"run steam"*)
            nohup steam >/dev/null 2>&1 &
            RESPONSE="Initializing Steam client."
            ;;

        *"system status"*|*"check system"*|*"system stats"*|*"system info"*)
            local LOAD MEM
            LOAD=$(uptime | awk -F'load average:' '{print $2}' | cut -d',' -f1 | xargs)
            MEM=$(free -h | awk '/^Mem:/ {print $3 " used of " $2}')
            RESPONSE="System load is at $LOAD, with $MEM memory currently active."
            ;;

        *"what time is it"*|*"current time"*|*"what is the time"*)
            RESPONSE="The current time is $(date '+%I:%M %p')."
            ;;

        *"update system"*|*"run system update"*)
            nohup konsole -- bash -c "ujust update; read -p 'Press Enter to close...'" >/dev/null 2>&1 &
            RESPONSE="Launching Bazzite system update in a new terminal."
            ;;

        *"stop listening"*|*"shutdown"*|*"go to sleep"*|*"exit atlas"*|*"stop atlas"*|*"goodbye"*)
            local BYE="Deactivating audio sensors. Goodbye, Operator."
            echo -e "🤖 $OLLAMA_MODEL:\n$BYE\n"
            python3 -c 'import json,sys; json.dump({"state":"stopped","msg":sys.argv[1]}, open("/tmp/cephalon_state.json","w"))' "$RESPONSE"
            echo "$RESPONSE" \
                | piper --model "$PIPER_MODEL" --length_scale 0.85 --output-raw \
                | pw-play --raw --rate 22050 --channels 1 --format s16 -
            systemctl --user stop atlas.service >/dev/null 2>&1 &
            return 99
            ;;

        *"start listening"*|*"wake up"*|*"start voice"*)
            RESPONSE="Voice listener online, Operator."
            echo -e "🤖 $OLLAMA_MODEL:\n$RESPONSE\n"
            python3 -c 'import json,sys; json.dump({"state":"listening","msg":sys.argv[1]}, open("/tmp/cephalon_state.json","w"))' "$RESPONSE"
            echo "$RESPONSE" \
                | piper --model "$PIPER_MODEL" --length_scale 0.85 --output-raw \
                | pw-play --raw --rate 22050 --channels 1 --format s16 -
            systemctl --user start atlas.service >/dev/null 2>&1 &
            return 0
            ;;
    esac

        echo "🤖 $OLLAMA_MODEL:"

    # Only call Ollama if no custom voice command matched
    if [ -z "$RESPONSE" ]; then

        # Auto-reset rolling context if older than 3 minutes
        if [ -f "$SUMMARY_FILE" ] && [ -n "$(find "$SUMMARY_FILE" -mmin +3 2>/dev/null)" ]; then
            echo "No prior context." > "$SUMMARY_FILE"
        fi

        local CURRENT_SUMMARY
        CURRENT_SUMMARY=$(cat "$SUMMARY_FILE")
        local FULL_PROMPT="$PROMPT"

        if [ -n "$CURRENT_SUMMARY" ] && ! grep -q "^No prior context yet\.$" "$SUMMARY_FILE"; then
            FULL_PROMPT="[Optional recent chat history — ignore completely if unrelated to the new question:]
$CURRENT_SUMMARY

[New question — answer ONLY this:]
$PROMPT"
        fi
        RESPONSE=$(ollama run "$OLLAMA_MODEL" "$FULL_PROMPT" | sed -E 's/\x1B\[[0-9;?]*[ -/]*[@-~]//g; /^Thinking\.\.\./,/^\.\.\.done thinking\./d; /<think>/,/<\/think>/d; s/https?:\/\/[^ ]+//g; s/[*#`_~>|]//g' | LC_ALL=C sed 's/[\x80-\xFF]//g' | tr '\n' ' ' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
    fi

    if [ -z "$RESPONSE" ]; then
        echo "❌ Empty response."
        return 1
    fi

    echo -e "$RESPONSE\n"

    python3 -c 'import json,sys; json.dump({"state":"speaking","msg":sys.argv[1]}, open("/tmp/cephalon_state.json","w"))' "$RESPONSE"

    # 2. Start ASCII voice animation in the background while speaking
    set +m
    {
    (
        local frames=(
            "▁▂▃▅▇▅▃▂▁  [CEPHALON SPEAKING]"
            "▂▃▅▇▅▃▂▁▂  [CEPHALON SPEAKING]"
            "▃▅▇▅▃▂▁▂▃  [CEPHALON SPEAKING]"
            "▅▇▅▃▂▁▂▃▅  [CEPHALON SPEAKING]"
            "▇▅▃▂▁▂▃▅▇  [CEPHALON SPEAKING]"
            "▅▃▂▁▂▃▅▇▅  [CEPHALON SPEAKING]"
            "▃▂▁▂▃▅▇▅▃  [CEPHALON SPEAKING]"
            "▂▁▂▃▅▇▅▃▂  [CEPHALON SPEAKING]"
        )
        tput civis 2>/dev/null
        while true; do
            for frame in "${frames[@]}"; do
                printf "\r\033[33m%s\033[0m" "$frame"
                sleep 0.08
            done
        done
    ) &
    local ANIM_PID=$!
    } 2>/dev/null
    disown "$ANIM_PID" 2>/dev/null
    set -m

    # Ensure animation and cursor clean up even if interrupted
    trap 'kill $ANIM_PID 2>/dev/null; printf "\r\033[K"; tput cnorm 2>/dev/null; trap - RETURN INT' RETURN INT

    # 3. Speak via Piper
    echo "$RESPONSE" \
        | piper --model "$PIPER_MODEL" --length_scale 0.85 --output-raw \
        | pw-play --raw --rate 22050 --channels 1 --format s16 -

    # 4. Stop animation and restore cursor
    kill "$ANIM_PID" 2>/dev/null
    wait "$ANIM_PID" 2>/dev/null
    printf "\r\033[K"
    tput cnorm 2>/dev/null
    trap - RETURN INT

    python3 -c 'import json,sys; json.dump({"state":"listening","msg":sys.argv[1]}, open("/tmp/cephalon_state.json","w"))' "$RESPONSE"

    # 5. Append compact turn log and keep only the last 3 turns (6 lines)
    grep -q "^No prior context\.$" "$SUMMARY_FILE" && : > "$SUMMARY_FILE"
    printf "User: %.160s\nAI: %.200s\n" "$PROMPT" "$RESPONSE" >> "$SUMMARY_FILE"
    tail -n 4 "$SUMMARY_FILE" > "${SUMMARY_FILE}.tmp" && mv "${SUMMARY_FILE}.tmp" "$SUMMARY_FILE"
}
