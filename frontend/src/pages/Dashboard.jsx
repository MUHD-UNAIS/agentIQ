import { useNavigate } from 'react-router-dom';
import { useEffect, useState } from 'react';

function Dashboard() {
  const navigate = useNavigate();
  const username = localStorage.getItem('username');
  const [selectedStat, setSelectedStat] = useState(null);
  const [activeNav, setActiveNav] = useState('overview');
  const [darkMode, setDarkMode] = useState(
    () => localStorage.getItem('dashboard-theme') === 'dark'
  );

  useEffect(() => {
    if (!localStorage.getItem('isAuthenticated')) {
      navigate('/');
    }
  }, [navigate]);

  const handleLogout = () => {
    localStorage.removeItem('isAuthenticated');
    localStorage.removeItem('username');
    navigate('/');
  };

  const toggleTheme = () => {
    setDarkMode((currentMode) => {
      const nextMode = !currentMode;
      localStorage.setItem('dashboard-theme', nextMode ? 'dark' : 'light');
      return nextMode;
    });
  };

  const pageContent = {
    overview: {
      eyebrow: 'YOUR WORKSPACE',
      title: 'Overview',
      description: 'Monitor and evaluate your AI coding agents.',
    },
    agents: {
      eyebrow: 'AGENT MANAGEMENT',
      title: 'AI Agents',
      description: 'Review the agent totals and activity tracked in this workspace.',
    },
    evaluations: {
      eyebrow: 'RUN HISTORY',
      title: 'Evaluations',
      description: 'See completed and currently running evaluation totals.',
    },
    benchmarks: {
      eyebrow: 'TASK LIBRARY',
      title: 'Benchmarks',
      description: 'Review available benchmark tasks and open the model playground.',
    },
    playground: {
      eyebrow: 'DEVELOPER TOOLS',
      title: 'Model Playground',
      description: 'Try the simulated model testing experience.',
    },
    status: {
      eyebrow: 'PLATFORM HEALTH',
      title: 'System Status',
      description: 'Check the reported status of the services in this workspace.',
    },
  };
  const currentPage = pageContent[activeNav] || pageContent.overview;
  const systemServices = [
    { name: 'API Server', status: 'Online' },
    { name: 'Database', status: 'Connected' },
    { name: 'Evaluation Engine', status: 'Ready' },
  ];
  const topAgents = [
    { name: 'Agent A', score: 92 },
    { name: 'Agent B', score: 85 },
    { name: 'Agent C', score: 76 },
  ];
  const overviewStats = [
    { key: 'agents', label: 'Total agents', value: '12', caption: 'Active agents' },
    { key: 'evaluations', label: 'Evaluations', value: '145', caption: 'Completed runs' },
    { key: 'progress', label: 'In progress', value: '3', caption: 'Currently running' },
    { key: 'passRate', label: 'Pass rate', value: '84.6%', caption: 'Across all runs' },
  ];
  const recentEvaluations = [
    { agent: 'Agent A', benchmark: 'Code generation', score: '92%', status: 'Passed' },
    { agent: 'Agent B', benchmark: 'Code review', score: '85%', status: 'Passed' },
    { agent: 'Agent C', benchmark: 'Bug fixing', score: '—', status: 'Running' },
  ];
  const activityPoints = [
    { day: 'Mon', x: 24, y: 170 },
    { day: 'Tue', x: 122, y: 132 },
    { day: 'Wed', x: 220, y: 149 },
    { day: 'Thu', x: 318, y: 74 },
    { day: 'Fri', x: 416, y: 100 },
    { day: 'Sat', x: 514, y: 48 },
    { day: 'Sun', x: 612, y: 24 },
  ];

  return (
    <div className={`dashboard-app${darkMode ? ' dashboard-app--dark' : ''}`}>
      <div className="dashboard-frame">
        <aside className="dashboard-sidebar">
          <button
            type="button"
            className="dashboard-brand"
            onClick={() => setActiveNav('overview')}
          >
            <span className="dashboard-brand-mark">IQ</span>
            <span>Agent <strong>IQ</strong></span>
          </button>

          <p className="dashboard-nav-caption">Workspace</p>
          <nav className="dashboard-nav" aria-label="Dashboard navigation">
            <button
              type="button"
              className={`dashboard-nav-link${activeNav === 'overview' ? ' is-active' : ''}`}
              aria-current={activeNav === 'overview' ? 'page' : undefined}
              onClick={() => setActiveNav('overview')}
            >
              <span className="dashboard-nav-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                  <rect x="3" y="3" width="7" height="7" rx="1" />
                  <rect x="14" y="3" width="7" height="7" rx="1" />
                  <rect x="3" y="14" width="7" height="7" rx="1" />
                  <rect x="14" y="14" width="7" height="7" rx="1" />
                </svg>
              </span>
              Dashboard
            </button>
            <button
              type="button"
              className={`dashboard-nav-link${activeNav === 'agents' ? ' is-active' : ''}`}
              aria-current={activeNav === 'agents' ? 'page' : undefined}
              onClick={() => setActiveNav('agents')}
            >
              <span className="dashboard-nav-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                  <circle cx="9" cy="8" r="3" />
                  <path d="M3 20v-1a6 6 0 0 1 12 0v1H3Z" />
                  <path d="M16 5.5a3 3 0 0 1 0 5.8M18 14a5 5 0 0 1 3 4.6V20h-3" />
                </svg>
              </span>
              AI Agents
            </button>
            <button
              type="button"
              className={`dashboard-nav-link${activeNav === 'evaluations' ? ' is-active' : ''}`}
              aria-current={activeNav === 'evaluations' ? 'page' : undefined}
              onClick={() => setActiveNav('evaluations')}
            >
              <span className="dashboard-nav-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                  <path d="M8 4h8l3 3v13H5V4h3Z" />
                  <path d="M9 4v4h6V4M8 13h8M8 17h5" />
                </svg>
              </span>
              Evaluations
            </button>
            <button
              type="button"
              className={`dashboard-nav-link${activeNav === 'benchmarks' ? ' is-active' : ''}`}
              aria-current={activeNav === 'benchmarks' ? 'page' : undefined}
              onClick={() => setActiveNav('benchmarks')}
            >
              <span className="dashboard-nav-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                  <path d="M4 19V5M4 19h17" />
                  <path d="m7 15 4-4 3 2 6-7" />
                </svg>
              </span>
              Benchmarks
            </button>
            <button
              type="button"
              className={`dashboard-nav-link${activeNav === 'playground' ? ' is-active' : ''}`}
              aria-current={activeNav === 'playground' ? 'page' : undefined}
              onClick={() => setActiveNav('playground')}
            >
              <span className="dashboard-nav-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                  <rect x="3" y="4" width="18" height="16" rx="2" />
                  <path d="m7 9 3 3-3 3m6 0h4" />
                </svg>
              </span>
              Playground
            </button>
            <button
              type="button"
              className={`dashboard-nav-link${activeNav === 'status' ? ' is-active' : ''}`}
              aria-current={activeNav === 'status' ? 'page' : undefined}
              onClick={() => setActiveNav('status')}
            >
              <span className="dashboard-nav-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                  <path d="m5 12 4 4L19 6" />
                  <circle cx="12" cy="12" r="9" />
                </svg>
              </span>
              System Status
            </button>
          </nav>

          <div className="dashboard-sidebar-status">
            <span className="dashboard-status-indicator" />
            <div>
              <strong>All systems operational</strong>
              <span>Agent IQ workspace</span>
            </div>
          </div>
        </aside>

        <div className="dashboard-main">
          <header className="dashboard-topbar">
            <div className="dashboard-workspace-label">
              <span className="dashboard-topbar-dot" />
              Evaluation workspace
            </div>
            <div className="dashboard-account">
              <div className="dashboard-avatar" aria-hidden="true">
                {(username || 'U').charAt(0).toUpperCase()}
              </div>
              <div className="dashboard-account-name">
                <span>Welcome back</span>
                <strong>{username || 'User'}</strong>
              </div>
              <button
                type="button"
                className="dashboard-theme-toggle"
                onClick={toggleTheme}
                aria-label={`Switch to ${darkMode ? 'light' : 'dark'} mode`}
                aria-pressed={darkMode}
                title={`Switch to ${darkMode ? 'light' : 'dark'} mode`}
              >
                {darkMode ? (
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true">
                    <circle cx="12" cy="12" r="4" />
                    <path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" />
                  </svg>
                ) : (
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true">
                    <path d="M20.5 15.5A8.5 8.5 0 0 1 8.5 3.5 8.5 8.5 0 1 0 20.5 15.5Z" />
                  </svg>
                )}
                <span>{darkMode ? 'Light mode' : 'Dark mode'}</span>
              </button>
              <button className="dashboard-logout" onClick={handleLogout}>
                Logout
              </button>
            </div>
          </header>

      <main className="dashboard-content" id={activeNav}>
        <section className="dashboard-page-heading">
          <div>
            <p className="dashboard-eyebrow">{currentPage.eyebrow}</p>
            <h1>{currentPage.title}</h1>
            <p>{currentPage.description}</p>
          </div>
          {activeNav === 'overview' ? (
            <button
              type="button"
              className="dashboard-primary-button"
              onClick={() => navigate('/test-models')}
              aria-label="Start a demo evaluation in the model playground"
            >
              <span aria-hidden="true">+</span>
              New evaluation
            </button>
          ) : (
            <span className="dashboard-heading-chip">
              <span className="dashboard-status-indicator" />
              Workspace online
            </span>
          )}
        </section>

        {activeNav === 'overview' && (
          <>
        <section className="dashboard-stats-grid" aria-label="Evaluation summary">
          {overviewStats.map((stat) => (
            <button
              type="button"
              key={stat.key}
              className={`dashboard-stat-card${selectedStat === stat.key ? ' is-selected' : ''}`}
              aria-pressed={selectedStat === stat.key}
              onClick={() => setSelectedStat(stat.key)}
            >
              <span className="dashboard-stat-label">{stat.label}</span>
              <strong className="dashboard-stat-value">{stat.value}</strong>
              <span className="dashboard-stat-caption">{stat.caption}</span>
            </button>
          ))}
        </section>

        <section className="dashboard-overview-grid" aria-label="Evaluation performance">
          <article className="dashboard-panel dashboard-activity-panel">
            <div className="dashboard-panel-heading">
              <div>
                <h2>Evaluation activity</h2>
                <p>Completed benchmark runs</p>
              </div>
              <span className="dashboard-period-label">Last 7 days</span>
            </div>
            <div className="dashboard-activity-chart">
              <svg
                viewBox="0 0 640 200"
                role="img"
                aria-label="Evaluation activity trend rising through the week"
                preserveAspectRatio="none"
              >
                <line x1="20" y1="40" x2="620" y2="40" />
                <line x1="20" y1="85" x2="620" y2="85" />
                <line x1="20" y1="130" x2="620" y2="130" />
                <line x1="20" y1="175" x2="620" y2="175" />
                <path
                  className="dashboard-chart-area"
                  d="M24 170 L122 132 L220 149 L318 74 L416 100 L514 48 L612 24 L612 180 L24 180 Z"
                />
                <path
                  className="dashboard-chart-line"
                  d="M24 170 L122 132 L220 149 L318 74 L416 100 L514 48 L612 24"
                />
                {activityPoints.map((point) => (
                  <circle
                    className="dashboard-chart-point"
                    cx={point.x}
                    cy={point.y}
                    key={point.day}
                    r="4"
                  />
                ))}
              </svg>
            </div>
            <div className="dashboard-chart-labels" aria-hidden="true">
              {activityPoints.map((point) => <span key={point.day}>{point.day}</span>)}
            </div>
          </article>

          <article className="dashboard-panel dashboard-top-agents-panel">
            <div className="dashboard-panel-heading">
              <div>
                <h2>Top agents</h2>
                <p>Sample pass rates</p>
              </div>
            </div>
            <div className="dashboard-agent-rankings">
              {topAgents.map((agent) => (
                <div className="dashboard-agent-ranking" key={agent.name}>
                  <div className="dashboard-agent-ranking-label">
                    <strong>{agent.name}</strong>
                    <span>{agent.score}%</span>
                  </div>
                  <div
                    className="dashboard-agent-progress"
                    role="progressbar"
                    aria-label={`${agent.name} pass rate`}
                    aria-valuemin="0"
                    aria-valuemax="100"
                    aria-valuenow={agent.score}
                  >
                    <span style={{ width: `${agent.score}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </article>
        </section>

        <section className="dashboard-panel dashboard-recent-panel" aria-label="Recent evaluations">
          <div className="dashboard-panel-heading">
            <div>
              <h2>Recent evaluations</h2>
              <p>Sample records from the demo workspace</p>
            </div>
            <button
              type="button"
              className="dashboard-panel-link"
              onClick={() => setActiveNav('evaluations')}
            >
              View all
            </button>
          </div>
          <div className="dashboard-table-wrap">
            <table className="dashboard-evaluation-table">
              <thead>
                <tr>
                  <th scope="col">Agent</th>
                  <th scope="col">Benchmark</th>
                  <th scope="col">Score</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {recentEvaluations.map((evaluation) => (
                  <tr key={`${evaluation.agent}-${evaluation.benchmark}`}>
                    <td>{evaluation.agent}</td>
                    <td>{evaluation.benchmark}</td>
                    <td>{evaluation.score}</td>
                    <td>
                      <span className={`dashboard-evaluation-status dashboard-evaluation-status--${evaluation.status.toLowerCase()}`}>
                        <span aria-hidden="true" />
                        {evaluation.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
          </>
        )}

        {activeNav === 'agents' && (
          <section className="dashboard-detail-grid" aria-label="Agent directory">
            <article className="dashboard-detail-card">
              <div className="dashboard-detail-card-heading">
                <span className="dashboard-stat-icon dashboard-stat-icon--lavender">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true">
                    <circle cx="9" cy="8" r="3" />
                    <path d="M3 20v-1a6 6 0 0 1 12 0v1H3Z" />
                  </svg>
                </span>
                <div>
                  <h2>Agent directory</h2>
                  <p>Current workspace summary</p>
                </div>
              </div>
              <div className="dashboard-detail-metrics">
                <div>
                  <strong>12</strong>
                  <span>Active AI agents</span>
                </div>
                <div>
                  <strong>3</strong>
                  <span>Running evaluations</span>
                </div>
              </div>
              <div className="dashboard-empty-state">
                <strong>Agent profiles are not available yet</strong>
                <p>This demo dashboard has summary totals, but individual agent records are not connected.</p>
              </div>
            </article>
            <article className="dashboard-detail-card">
              <h2>Agent activity</h2>
              <p className="dashboard-detail-description">Workspace-level activity at a glance.</p>
              <div className="dashboard-detail-list">
                <div><span>Active AI agents</span><strong>12</strong></div>
                <div><span>Evaluations in progress</span><strong>3</strong></div>
                <div><span>Completed evaluations</span><strong>145</strong></div>
              </div>
            </article>
          </section>
        )}

        {activeNav === 'evaluations' && (
          <section className="dashboard-detail-grid" aria-label="Evaluation summary">
            <article className="dashboard-detail-card">
              <div className="dashboard-detail-card-heading">
                <span className="dashboard-stat-icon dashboard-stat-icon--lime">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true">
                    <path d="M8 4h8l3 3v13H5V4h3Z" />
                    <path d="M9 4v4h6V4M8 13h8M8 17h5" />
                  </svg>
                </span>
                <div>
                  <h2>Evaluation summary</h2>
                  <p>Activity reported for this workspace</p>
                </div>
              </div>
              <div className="dashboard-detail-metrics">
                <div>
                  <strong>145</strong>
                  <span>Completed tests</span>
                </div>
                <div>
                  <strong>3</strong>
                  <span>Currently running</span>
                </div>
              </div>
              <div className="dashboard-empty-state">
                <strong>Run history is not available yet</strong>
                <p>Individual evaluation results are not connected to this demo dashboard.</p>
              </div>
            </article>
            <article className="dashboard-detail-card dashboard-detail-card--action">
              <h2>Try the model playground</h2>
              <p className="dashboard-detail-description">Explore the testing interface. Model replies are simulated in this demo.</p>
              <button
                className="dashboard-primary-button"
                onClick={() => navigate('/test-models')}
              >
                Open Model Playground
              </button>
            </article>
          </section>
        )}

        {activeNav === 'benchmarks' && (
          <section className="dashboard-detail-grid" aria-label="Benchmark tasks">
            <article className="dashboard-detail-card">
              <div className="dashboard-detail-card-heading">
                <span className="dashboard-stat-icon dashboard-stat-icon--lavender">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true">
                    <path d="M4 19V5M4 19h17" />
                    <path d="m7 15 4-4 3 2 6-7" />
                  </svg>
                </span>
                <div>
                  <h2>Available benchmark tasks</h2>
                  <p>Task count reported for this workspace</p>
                </div>
              </div>
              <div className="dashboard-detail-metrics dashboard-detail-metrics--single">
                <div>
                  <strong>28</strong>
                  <span>Benchmark tasks</span>
                </div>
              </div>
              <div className="dashboard-empty-state">
                <strong>Task details are not available yet</strong>
                <p>The demo includes a task count, but not individual benchmark descriptions.</p>
              </div>
            </article>
            <article className="dashboard-detail-card dashboard-detail-card--action">
              <h2>Explore model testing</h2>
              <p className="dashboard-detail-description">Open the model playground to try its simulated testing experience.</p>
              <button
                className="dashboard-primary-button"
                onClick={() => navigate('/test-models')}
              >
                Open Model Playground
              </button>
            </article>
          </section>
        )}

        {activeNav === 'playground' && (
          <section className="dashboard-detail-grid" aria-label="Model playground">
            <article className="dashboard-detail-card dashboard-detail-card--action">
              <h2>Try a model evaluation</h2>
              <p className="dashboard-detail-description">
                Open the playground to explore the simulated model testing experience.
              </p>
              <button
                type="button"
                className="dashboard-primary-button"
                onClick={() => navigate('/test-models')}
              >
                Open model playground
              </button>
            </article>
          </section>
        )}

        {activeNav === 'status' && (
          <section className="dashboard-detail-grid" aria-label="System services">
            <article className="dashboard-detail-card dashboard-detail-card--status">
              <div className="dashboard-detail-card-heading">
                <span className="dashboard-status-icon">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true">
                    <path d="m5 12 4 4L19 6" />
                    <circle cx="12" cy="12" r="9" />
                  </svg>
                </span>
                <div>
                  <h2>Service health</h2>
                  <p>Reported status for the Agent IQ workspace</p>
                </div>
                <span className="dashboard-stat-badge">Operational</span>
              </div>
              <div className="dashboard-service-list dashboard-service-list--detail">
                {systemServices.map((service) => (
                  <div className="dashboard-service-row" key={service.name}>
                    <div>
                      <span className="dashboard-status-indicator" />
                      <span>{service.name}</span>
                    </div>
                    <strong>{service.status}</strong>
                  </div>
                ))}
              </div>
            </article>
            <article className="dashboard-detail-card">
              <h2>Workspace status</h2>
              <p className="dashboard-detail-description">All services shown here are marked operational.</p>
              <div className="dashboard-detail-list">
                <div><span>Services checked</span><strong>3</strong></div>
                <div><span>Agents tracked</span><strong>12</strong></div>
                <div><span>Evaluations running</span><strong>3</strong></div>
              </div>
            </article>
          </section>
        )}
      </main>
        </div>
      </div>
    </div>
  );
}

export default Dashboard;
