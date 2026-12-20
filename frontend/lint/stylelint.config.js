/** Colors are written only in the theme tokens; every other style uses the tokens. The interface has no dark theme. */
const COLOR_FUNCTIONS = ["rgb", "rgba", "hsl", "hsla", "hwb", "lab", "lch", "oklab", "oklch", "color"];

export default {
  rules: {
    "color-no-hex": true,
    "color-named": "never",
    "function-disallowed-list": [...COLOR_FUNCTIONS, "light-dark"],
    "media-feature-name-disallowed-list": ["prefers-color-scheme"],
    "property-disallowed-list": ["color-scheme"],
  },
  overrides: [
    {
      files: ["../src/theme/tokens.css"],
      rules: {
        "color-no-hex": null,
        "color-named": null,
        "function-disallowed-list": ["light-dark"],
        "property-disallowed-list": null,
      },
    },
  ],
};
