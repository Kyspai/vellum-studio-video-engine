import { continueRender, delayRender, staticFile } from "remotion";

let fontsLoaded = false;

export const loadVellumFonts = (): void => {
  if (fontsLoaded || typeof document === "undefined") {
    return;
  }
  fontsLoaded = true;
  const handle = delayRender("Loading Vellum Studio local fonts");

  const specs = [
    { family: "Cormorant Garamond", file: "fonts/CormorantGaramond-Regular.ttf", weight: "400", style: "normal" },
    { family: "Cormorant Garamond", file: "fonts/CormorantGaramond-SemiBold.ttf", weight: "600", style: "normal" },
    { family: "Cormorant Garamond", file: "fonts/CormorantGaramond-Italic.ttf", weight: "400", style: "italic" },
    { family: "Montserrat", file: "fonts/Montserrat-Regular.ttf", weight: "400", style: "normal" },
    { family: "Montserrat", file: "fonts/Montserrat-Medium.ttf", weight: "500", style: "normal" },
    { family: "Montserrat", file: "fonts/Montserrat-SemiBold.ttf", weight: "600", style: "normal" },
  ];

  Promise.all(
    specs.map(async (s) => {
      const face = new FontFace(s.family, `url('${staticFile(s.file)}') format('truetype')`, {
        weight: s.weight,
        style: s.style,
      });
      const loaded = await face.load();
      document.fonts.add(loaded);
    })
  )
    .then(() => continueRender(handle))
    .catch(() => continueRender(handle));
};
