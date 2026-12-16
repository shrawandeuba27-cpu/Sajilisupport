import { Routes, Route, Navigate } from "react-router-dom";
import Landing from "./site/Landing.jsx";
import Auth from "./site/Auth.jsx";
import Shell from "./app/Shell.jsx";
import Overview from "./app/Overview.jsx";
import LiveInbox from "./app/inbox/LiveInbox.jsx";
import IssueExplorer from "./app/IssueExplorer.jsx";
import { Delivery, Payments, Returns, Products, Sellers, Locations } from "./app/Ops.jsx";
import RootCauses from "./app/RootCauses.jsx";
import Alerts from "./app/Alerts.jsx";
import ModelQA from "./app/ModelQA.jsx";
import Settings from "./app/Settings.jsx";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Auth mode="login" />} />
      <Route path="/signup" element={<Auth mode="signup" />} />
      <Route path="/app" element={<Shell />}>
        <Route index element={<Navigate to="overview" replace />} />
        <Route path="overview" element={<Overview />} />
        <Route path="live-inbox" element={<LiveInbox />} />
        <Route path="issue-explorer" element={<IssueExplorer />} />
        <Route path="delivery" element={<Delivery />} />
        <Route path="payments" element={<Payments />} />
        <Route path="returns" element={<Returns />} />
        <Route path="products" element={<Products />} />
        <Route path="sellers" element={<Sellers />} />
        <Route path="locations" element={<Locations />} />
        <Route path="root-causes" element={<RootCauses />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="model-qa" element={<ModelQA />} />
        <Route path="settings" element={<Settings />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
