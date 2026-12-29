import { Component } from "react";
import { Shell } from "./components/Shell.jsx";
import { useHashRoute } from "./hooks/useHashRoute.js";
import { History } from "./pages/History.jsx";
import { Overview } from "./pages/Overview.jsx";
import { Advanced } from "./pages/Advanced.jsx";
import { Scanner } from "./pages/Scanner.jsx";
import { Setup } from "./pages/Setup.jsx";
import { Connect } from "./pages/Connect.jsx";
import { ThreatReport } from "./pages/ThreatReport.jsx";
import { WatchedFolders } from "./pages/WatchedFolders.jsx";
import { Quarantine } from "./pages/Quarantine.jsx";
import { Approvals } from "./pages/Approvals.jsx";

export default function App() {
  const route = useHashRoute();
  const routeKey = `${route.name}:${route.id || ""}:${route.section || ""}`;
  let page = <Overview />;
  if (route.name === "scan") page = <Scanner />;
  else if (route.name === "report") page = <ThreatReport scanId={route.id || ""} />;
  else if (route.name === "history") page = <History />;
  else if (route.name === "advanced") page = <Advanced section={route.section || "hub"} />;
  else if (route.name === "setup") page = <Setup />;
  else if (route.name === "connect") page = <Connect />;
  else if (route.name === "watched") page = <WatchedFolders />;
  else if (route.name === "quarantine") page = <Quarantine />;
  else if (route.name === "approvals") page = <Approvals />;

  return (
    <Shell route={route}>
      <Boundary resetKey={routeKey}>{page}</Boundary>
    </Shell>
  );
}

class Boundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError() {
    return { error: true };
  }

  componentDidUpdate(previous) {
    if (previous.resetKey !== this.props.resetKey && this.state.error) {
      this.setState({ error: null });
    }
  }

  render() {
    if (this.state.error) {
      return <p className="banner">The dashboard hit an unexpected error. Reload the page.</p>;
    }
    return this.props.children;
  }
}
