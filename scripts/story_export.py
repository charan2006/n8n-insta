"""Render the launch films using the same director and content as the daily worker."""
import sys
from datetime import timedelta
from pathlib import Path

from PIL import Image
from purffle_shorts.config import Settings
from story_art import Director
from story_render import perform,produce
import stories


def main():
    preview = "--preview" in sys.argv
    numbers = [int(a) for a in sys.argv[1:] if a.isdecimal()] or range(1,len(stories.FILMS)+1)
    for part in numbers:
        item = stories.launch(stories.START+timedelta(days=part-1))
        folder = Path.cwd()/str(part)
        folder.mkdir(exist_ok=True)
        if preview:
            seconds,starts,chunks,mouth = perform(item,folder)
            director = Director(item,starts+[seconds],chunks,mouth)
            grid = Image.new("RGB",(7*216,384))
            for i,start in enumerate(starts):
                frame = director.frame(start+(director.times[i+1]-start)*.63)
                grid.paste(frame.resize((216,384)),(i*216,0))
            grid.save(folder/"board.jpg",quality=94)
            director.close()
        else:
            produce({"scheduled_at":True},Settings.from_env(),lambda *args:None,item,folder)


if __name__=="__main__":
    main()
