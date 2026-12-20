/** Colors are written only in the theme tokens, which also hold the dark theme; every other style uses the tokens. */
const COLOR_FUNCTIONS = ["rgb", "rgba", "hsl", "hsla", "hwb", "lab", "lch", "oklab", "oklch", "color", "light-dark"];

export default {
  rules: {
    "color-no-hex": true,
    "color-named": "never",
    "function-disallowed-list": COLOR_FUNCTIONS,
    "media-feature-name-disallowed-list": ["prefers-color-scheme"],
    "property-disallowed-list": ["color-scheme"],
  },
  overrides: [
    {
      files: ["../src/theme/tokens.css"],
      rules: {
        "color-no-hex": null,
        "color-named": null,
        "function-disallowed-list": null,
        "media-feature-name-disallowed-list": null,
        "property-disallowed-list": null,
      },
    },
  ],
};
