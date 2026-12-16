import { useEffect, useState } from 'react';
import { Home } from './components/Home';
import { LecturePage } from './components/LecturePage';
import { useTheme } from './lib/theme';

/** Tiny hash router: #/ is home, #/lecture/12 is a lecture. */
function useRoute() {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const onChange = () => { setHash(window.location.hash); window.scrollTo(0, 0); };
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);
  return hash;
}

export function App() {
  const route = useRoute();
  const [theme, toggleTheme] = useTheme();
  const match = route.match(/^#\/lecture\/(\d+)/);
  return (
    <>
      <header className="topbar">
        <a href="#/" className="logo"><span className="logo-mark">▶</span> StudyReel</a>
        <button className="theme-toggle" onClick={toggleTheme} aria-label="Switch light or dark theme">
          {theme === 'light' ? '☾ Night mode' : '☀ Day mode'}
        </button>
      </header>
      {match ? <LecturePage key={match[1]} id={Number(match[1])} /> : <Home />}
    </>
  );
}
