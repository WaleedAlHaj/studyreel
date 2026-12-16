import { useEffect, useState } from 'react';
import type { Flashcard } from '../lib/types';
import { formatTime } from '../lib/time';

interface Props {
  cards: Flashcard[];
  onSeek: (t: number) => void;
  /** Only the visible tab listens to the keyboard. */
  active: boolean;
}

/**
 * One big card at a time: flip it, then mark it "Got it" or "Still learning".
 * Afterwards you can go through only the cards you're still learning.
 */
export function Flashcards({ cards, onSeek, active }: Props) {
  const [showAll, setShowAll] = useState(false);
  const [onlyLearning, setOnlyLearning] = useState(false);
  const [position, setPosition] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [known, setKnown] = useState<Set<number>>(new Set());
  const [flippedInGrid, setFlippedInGrid] = useState<Set<number>>(new Set());

  // The deck being studied: every card, or only the ones not marked "Got it".
  const deck = cards.map((_, i) => i).filter((i) => !onlyLearning || !known.has(i));
  const pos = Math.min(position, Math.max(0, deck.length - 1));
  const cardIndex = deck[pos];
  const card = cardIndex === undefined ? undefined : cards[cardIndex];

  const go = (p: number) => {
    setPosition(Math.max(0, Math.min(deck.length - 1, p)));
    setFlipped(false);
  };

  const mark = (gotIt: boolean) => {
    if (cardIndex === undefined) return;
    setKnown((prev) => {
      const next = new Set(prev);
      if (gotIt) next.add(cardIndex); else next.delete(cardIndex);
      return next;
    });
    setFlipped(false);
    // In "still learning" mode a card marked "Got it" leaves the deck, so the next card slides into this position.
    if (!(onlyLearning && gotIt)) setPosition((p) => Math.min(p + 1, deck.length - 1));
  };

  const reviewLearning = () => { setOnlyLearning(true); setPosition(0); setFlipped(false); };
  const reviewAll = () => { setOnlyLearning(false); setPosition(0); setFlipped(false); };

  useEffect(() => {
    if (!active || showAll) return;
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest('input, textarea, select, [contenteditable="true"]')) return;
      if (e.key === 'ArrowRight') { e.preventDefault(); go(pos + 1); }
      if (e.key === 'ArrowLeft') { e.preventDefault(); go(pos - 1); }
      if (e.key === ' ' || e.key === 'Enter') {
        if ((e.target as HTMLElement).closest('button') && e.key === 'Enter') return; // let focused buttons work
        e.preventDefault();
        setFlipped((f) => !f);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  const learningCount = cards.length - known.size;

  return (
    <div className="flashcards">
      <div className="slides-toolbar">
        <div className="segmented">
          <button className={!showAll ? 'on' : ''} onClick={() => setShowAll(false)}>One at a time</button>
          <button className={showAll ? 'on' : ''} onClick={() => setShowAll(true)}>All cards</button>
        </div>
        <span className="deck-count">
          <span className="count-known">✓ {known.size} got it</span> · <span>{learningCount} still learning</span>
        </span>
      </div>

      {showAll ? (
        <div className="cards">
          {cards.map((c, i) => {
            const isFlipped = flippedInGrid.has(i);
            return (
              <div key={i} className={`card ${isFlipped ? 'card-flipped' : ''}`}>
                <button className="card-face" onClick={() => setFlippedInGrid((prev) => {
                  const next = new Set(prev);
                  if (next.has(i)) next.delete(i); else next.add(i);
                  return next;
                })}>
                  <span className="card-side">{isFlipped ? 'Answer' : 'Question'}{known.has(i) ? ' · ✓' : ''}</span>
                  <span className="card-text">{isFlipped ? c.back : c.front}</span>
                </button>
                <button className="time-link" onClick={() => onSeek(c.time)}>▶ {formatTime(c.time)}</button>
              </div>
            );
          })}
        </div>
      ) : card === undefined ? (
        <div className="deck-done">
          <h2>You got every card.</h2>
          <p className="lead">Nothing left in "still learning".</p>
          <button className="primary" onClick={() => { setKnown(new Set()); reviewAll(); }}>Start again with all {cards.length} cards</button>
        </div>
      ) : (
        <>
          {onlyLearning && <p className="hint">Reviewing only the cards you're still learning.</p>}
          <button
            className={`flashcard ${flipped ? 'flashcard-flipped' : ''}`}
            onClick={() => setFlipped((f) => !f)}
            aria-label={flipped ? 'Show the question' : 'Show the answer'}
          >
            <span className="flashcard-inner">
              <span className="flashcard-face flashcard-front">
                <span className="card-side">Question · {pos + 1} of {deck.length}</span>
                <span className="flashcard-text">{card.front}</span>
                <span className="flip-hint">Click or press Space to see the answer</span>
              </span>
              <span className="flashcard-face flashcard-back">
                <span className="card-side">Answer{known.has(cardIndex) ? ' · ✓ got it' : ''}</span>
                <span className="flashcard-text answer">{card.back}</span>
              </span>
            </span>
          </button>

          <div className="judge" aria-hidden={!flipped}>
            <button className="judge-learning" disabled={!flipped} onClick={() => mark(false)}>↻ Still learning</button>
            <button className="judge-got" disabled={!flipped} onClick={() => mark(true)}>✓ Got it</button>
          </div>

          <div className="slide-nav">
            <button onClick={() => go(pos - 1)} disabled={pos === 0}>← Previous</button>
            <button className="time-link" onClick={() => onSeek(card.time)}>▶ Explained at {formatTime(card.time)}</button>
            <button onClick={() => go(pos + 1)} disabled={pos === deck.length - 1}>Next →</button>
          </div>

          <div className="deck-actions">
            {!onlyLearning && known.size > 0 && learningCount > 0 && (
              <button onClick={reviewLearning}>Review only the {learningCount} I'm still learning</button>
            )}
            {onlyLearning && <button onClick={reviewAll}>Back to all {cards.length} cards</button>}
          </div>
          <p className="kbd-hint">Tip: ← → to move, Space to flip</p>
        </>
      )}
    </div>
  );
}
