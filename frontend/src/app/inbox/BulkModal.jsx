import { useState } from "react";
import { Modal, Pill, UrgencyPill } from "../../components/ui.jsx";
import { CLUSTER } from "../../data/demo.js";
import { useStore } from "../../store.jsx";
import { ago } from "../../lib/analytics.js";

// Reply to everyone who wrote about the same issue. Critical and fraud-flagged conversations are never included by default.
export default function BulkModal({ clusterId, onClose }) {
  const { messages, bulkReply, now } = useStore();
  const cl = CLUSTER[clusterId];
  const open = messages.filter((m) => m.cluster === clusterId && (m.status === "New" || m.status === "Open"));
  const safe = open.filter((m) => m.urgency !== "Critical" && !m.fraud);
  const held = open.length - safe.length;
  const [skip, setSkip] = useState(new Set());
  const ids = safe.filter((m) => !skip.has(m.id)).map((m) => m.id);
  const [resolve, setResolve] = useState(false);
  const toggle = (id) => setSkip((s) => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n; });
  const preview = cl.reply.replace("{first}", "Aayush");
  return (
    <Modal wide title={`Reply to everyone about "${cl.name}"`} onClose={onClose}
      footer={<><button type="button" className="btn" onClick={onClose}>Cancel</button><button type="button" className="btn primary" disabled={!ids.length} onClick={() => { bulkReply(ids, clusterId, { resolve }); onClose(); }}>Send to {ids.length} conversation{ids.length === 1 ? "" : "s"}</button></>}>
      <p className="muted">One reply, personalised with each customer's first name. You can undo for a few seconds after sending.</p>
      <p className="eyebrow">REPLY THAT WILL BE SENT</p>
      <div className="draft-box">{preview}</div>
      <label className="check-row"><input type="checkbox" checked={resolve} onChange={(e) => setResolve(e.target.checked)} /> Also mark these conversations resolved</label>
      {held > 0 && <p className="callout warn"><b>{held} held back.</b> Critical or fraud-flagged conversations need a person to read them one by one.</p>}
      <p className="eyebrow">RECIPIENTS ({ids.length} of {safe.length} selected)</p>
      <ul className="recipients">
        {safe.slice(0, 60).map((m) => (
          <li key={m.id}><label><input type="checkbox" checked={!skip.has(m.id)} onChange={() => toggle(m.id)} /><span className="r-name">{m.customer.name}</span><span className="r-text">{m.text}</span><span className="muted small">{ago(m.createdAt, now)}</span></label></li>
        ))}
        {safe.length === 0 && <li className="muted">Nobody is waiting on this issue.</li>}
      </ul>
    </Modal>
  );
}
