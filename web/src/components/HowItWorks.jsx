import { useEffect, useRef } from 'react';
import { X } from 'lucide-react';

export default function HowItWorks({ open, onClose }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    if (open && !dialog.open) dialog.showModal();
    else if (!open && dialog.open) dialog.close();
  }, [open]);
  return <dialog ref={ref} className="how-dialog" onClose={onClose} onClick={event => { if (event.target === ref.current) onClose(); }} aria-labelledby="how-title">
    <div className="dialog-heading"><h2 id="how-title">How it works</h2><button type="button" className="icon-button" onClick={onClose} aria-label="Close how it works"><X size={20} /></button></div>
    <p>Set a specific learning goal, the reading grade, and what the student already understands. Grade guides ordinary language; it does not establish subject knowledge. Choose whether the text stays visible or is spoken aloud.</p>
    <p>Average and peak count Jev’s active word/idea groups plus accepted extra connection units. Unresolved connections make the estimate provisional and may change it; they do not erase valid group counts. Multiple lines can belong to one connection unit. Select text, then a slot, to inspect its exact source words. Lines show separately checked meaning relationships; sharing a group alone does not create a line.</p>
    <p>Slots are a comparison setting. Confidence describes the available evidence for the grouping; it is not a probability that the student will understand. Compare revisions with the same learner settings, then check understanding with the student.</p>
    <p>Research supports <a href="https://doi.org/10.1007/s10648-023-09782-w" target="_blank" rel="noreferrer">considering interacting ideas and prior knowledge</a>. These numerical estimates have not been validated against student outcomes.</p>
    <p className="dialog-privacy">Text and learner context go to TypeSafe’s Jev API; your key stays on this computer.</p>
  </dialog>;
}
