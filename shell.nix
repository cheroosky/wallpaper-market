# Python with PySide6 from your own channel, so it matches the graphics driver
{ pkgs ? import <nixpkgs> { } }: pkgs.python3.withPackages (p: [ p.pyside6 ])
