"""Demo launcher: pre-populates queue with 5 real videos to show parallel downloading."""
import sys
sys.path.insert(0, ".")

from ui.app import App

VIDEOS = [
    ("14 - How to backtest strategies?",           "https://www.youtube.com/watch?v=nXqW2glBHUM", 807),
    ("13 - Build trading strategy with WebSocket", "https://www.youtube.com/watch?v=sJyV2UmgpQI", 724),
    ("12 - Symbol format guide",                   "https://www.youtube.com/watch?v=1TjugxsnfwY", 583),
    ("11 - How to handle errors?",                 "https://www.youtube.com/watch?v=liKH0Q6llnM", 621),
    ("10 - Market data and live feed",             "https://www.youtube.com/watch?v=liKH0Q6llnM", 543),
]

app = App()
for name, url, dur in VIDEOS:
    app.manager.add(name, url, "360p (MP4)", "FYERS API - Python",
                    f"https://i.ytimg.com/vi/{url.split('=')[-1]}/mqdefault.jpg", dur)
app.show("queue")
app.screens["queue"].rebuild()

# Auto-start downloads 1 second after launch so we can see parallel workers in action
app.after(1000, app.start_queue)

app.mainloop()
