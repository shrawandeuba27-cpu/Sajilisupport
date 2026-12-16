import Icon from "./Icon.jsx";

// A row of boxes joined by arrows. Plain HTML so it wraps on phones and follows the light and dark themes.
export default function Pipeline({ label, nodes }) {
  return (
    <ol className="pipe" aria-label={label}>
      {nodes.map((n) => (
        <li key={n.title} className={`pipe-node ${n.tone || ""}`}>
          <span className="pipe-ico"><Icon name={n.icon} size={16} /></span>
          <b>{n.title}</b>
          <small>{n.text}</small>
        </li>
      ))}
    </ol>
  );
}

export const MESSAGE_IN = [
  { icon: "user", title: "Customer writes", text: "On WhatsApp, Messenger, Instagram or TikTok." },
  { icon: "globe", title: "Platform pushes it", text: "Meta (or TikTok) POSTs a signed webhook to your server.", tone: "plat" },
  { icon: "shield", title: "Gateway checks it", text: "Verifies the signature, drops repeats, finds the company, makes one message shape.", tone: "us" },
  { icon: "zap", title: "Classifier labels it", text: "Category, urgency, team. Fraud words are always Critical.", tone: "us" },
  { icon: "inbox", title: "Live Inbox", text: "An agent sees it, ranked by urgency." },
];
export const REPLY_OUT = [
  { icon: "edit", title: "Agent replies", text: "In Live Inbox, same as today." },
  { icon: "clock", title: "Gateway checks the window", text: "Free-form replies only inside 24 hours of the customer's last message.", tone: "us" },
  { icon: "send", title: "Platform delivers", text: "Sent with the customer's own access token.", tone: "plat" },
];
export const ENTERPRISE_FLOW = [
  { icon: "server", title: "Their system", text: "A chat tool or CRM at a company like Daraz." },
  { icon: "key", title: "Signed request", text: "POST /v1/classify/{id} with a timestamp and an HMAC signature.", tone: "plat" },
  { icon: "shield", title: "Gateway checks it", text: "Signature, time window, repeat message id, batch size.", tone: "us" },
  { icon: "zap", title: "Classifier labels it", text: "Same model and safety override as every other channel.", tone: "us" },
  { icon: "send", title: "Result goes back", text: "In the response, and signed to their callback URL.", tone: "plat" },
];
