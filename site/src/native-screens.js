// Native app screen images.
(() => {
  const sources = /*NATIVE-SOURCE-DATA*/;
  const theme = new URLSearchParams(location.search).get('theme') === 'light' ? 'light' : 'dark';
  const templates = Object.fromEntries(Object.entries(sources).map(([key,source]) => [key, `<figure class="native-screen"><img data-src="${source.nativeCapture[theme]}" width="1206" height="2622" alt="${source.title}" decoding="async"></figure>`]));
  window.WINNOW_SCREENS = {templates,sources,nativeCaptures:true,revision:/*NATIVE-SOURCE-REVISION*/};
})();
