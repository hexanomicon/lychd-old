# Overview

The command starts in `lychd.__main__`. It asks `Settings` for the Rune directory and prints the answer. To read a particular file, Python code calls `Rune.load(path)`. An `Animator` pairs a Rune with a `Connector`, whose `base_url` identifies the runtime endpoint. [Summoning](summoning.md) gives the command you can run today.
