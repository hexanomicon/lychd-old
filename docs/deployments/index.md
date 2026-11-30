# Deployments

To run from a checkout with your own Rune directory, create `my-config.toml` containing `runes_dir = "my-runes"`. From the checkout root, run `uv run --locked python -m lychd --config my-config.toml`. The printed path resolves `my-runes` relative to the configuration file.
