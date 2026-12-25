# Wallpaper Market

browse live wallpapers and set them on ur kde desktop in one click

works with the [Smart Video Wallpaper Reborn](https://github.com/luisbocanegra/plasma-smart-video-wallpaper-reborn) plugin so u need that installed first

wallpapers come from [motionbgs.com](https://motionbgs.com) and downloads land in `~/.local/share/wallpapers/videos`

run it with `./wallpaper-market` needs python with PySide6

on nixos do `nix-build shell.nix -o python-env` then put the path to `python-env/bin/python3` in a file called `.python-path`

not affiliated with motionbgs the wallpapers belong to whoever made them so check with them before u reuse one anywhere else

MIT license for the code
