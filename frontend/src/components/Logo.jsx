import { Link } from "react-router-dom";
export default function Logo({ dark }) {
  return (
    <Link to="/" className={`site-logo ${dark ? "on-dark" : ""}`} aria-label="SajiloSupport home">
      <span className="brand-mark" aria-hidden="true">S</span>
      <span className="brand-text"><span className="name">SajiloSupport</span><span className="sub">INTELLIGENCE</span></span>
    </Link>
  );
}
