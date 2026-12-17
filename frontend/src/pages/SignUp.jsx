import { useState } from 'react';
import { Link } from 'react-router-dom';

function SignUp() {
  const [form, setForm] = useState({
    fullName: '',
    username: '',
    email: '',
    password: '',
    confirmPassword: '',
  });
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
    setMessage('');
    setError('');
  };

  const handleSubmit = (event) => {
    event.preventDefault();

    if (form.password !== form.confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    // Account creation will be connected to the backend later.
    setMessage('Form complete. Account creation is not connected yet.');
  };

  const inputClassName = 'w-full rounded-xl border border-gray-200 bg-gray-50 px-4 py-3 text-gray-900 outline-none transition focus:border-blue-500 focus:bg-white focus:ring-4 focus:ring-blue-500/10';

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-gradient-to-br from-blue-50 via-cyan-50 to-teal-50 p-4">
      <div className="pointer-events-none absolute -left-16 top-12 h-72 w-72 rounded-full bg-blue-200/40 blur-3xl" />
      <div className="pointer-events-none absolute -right-16 bottom-8 h-80 w-80 rounded-full bg-cyan-200/40 blur-3xl" />

      <main className="relative z-10 w-full max-w-lg">
        <header className="mb-7 text-center">
          <h1 className="mb-2 text-4xl font-bold text-gray-900">
            Agent<span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-600 via-cyan-600 to-teal-600">IQ</span>
          </h1>
        </header>

        <section className="rounded-2xl border border-gray-100 bg-white p-8 shadow-xl">
          <div className="mb-6">
            <h2 className="text-2xl font-bold text-gray-900">Sign up</h2>
            <p className="mt-1 text-sm text-gray-600">Enter your details to get started.</p>
          </div>

          {error && (
            <p role="alert" className="mb-5 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              {error}
            </p>
          )}

          {message && (
            <p role="status" className="mb-5 rounded-xl border border-blue-200 bg-blue-50 p-3 text-sm text-blue-800">
              {message}
            </p>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="fullName" className="mb-2 block text-sm font-semibold text-gray-700">Full name</label>
              <input id="fullName" name="fullName" autoComplete="name" value={form.fullName} onChange={handleChange} className={inputClassName} placeholder="Your name" required />
            </div>

            <div>
              <label htmlFor="username" className="mb-2 block text-sm font-semibold text-gray-700">Username</label>
              <input id="username" name="username" autoComplete="username" value={form.username} onChange={handleChange} className={inputClassName} placeholder="Choose a username" required />
            </div>

            <div>
              <label htmlFor="email" className="mb-2 block text-sm font-semibold text-gray-700">Email address</label>
              <input id="email" name="email" type="email" autoComplete="email" value={form.email} onChange={handleChange} className={inputClassName} placeholder="you@example.com" required />
            </div>

            <div>
              <label htmlFor="password" className="mb-2 block text-sm font-semibold text-gray-700">Password</label>
              <input id="password" name="password" type="password" autoComplete="new-password" minLength={8} value={form.password} onChange={handleChange} className={inputClassName} placeholder="At least 8 characters" required />
            </div>

            <div>
              <label htmlFor="confirmPassword" className="mb-2 block text-sm font-semibold text-gray-700">Confirm password</label>
              <input id="confirmPassword" name="confirmPassword" type="password" autoComplete="new-password" minLength={8} value={form.confirmPassword} onChange={handleChange} className={inputClassName} placeholder="Enter your password again" required />
            </div>

            <button type="submit" className="w-full rounded-xl bg-gradient-to-r from-blue-600 via-cyan-600 to-teal-600 py-3.5 font-semibold text-white shadow-lg transition hover:brightness-105 active:scale-[0.99]">
              Create account
            </button>
          </form>

          <div className="mt-6 text-center text-sm text-gray-600">
            Already have an account?{' '}
            <Link to="/" className="font-semibold text-blue-600 transition hover:text-blue-700">Sign in</Link>
          </div>
        </section>
      </main>
    </div>
  );
}

export default SignUp;
