'use client'

/**
 * User Profile Settings Page - Sprint 48
 *
 * Personal account settings: display name, email, password.
 * Separate from Practice Settings (materiality, weighted config).
 */

import { useState, useEffect } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useUserProfile } from '@/contexts/UserProfileContext'
import { AccountDataSection } from '@/components/settings/AccountDataSection'
import { PageMasthead } from '@/components/ui/ledger'
import { Reveal } from '@/components/ui/Reveal'
import type { ProfileUpdate } from '@/types/auth'

export default function ProfileSettingsPage() {
  const router = useRouter()
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const { updateProfile, changePassword } = useUserProfile()

  // Profile form state
  const [profileName, setProfileName] = useState('')
  const [profileEmail, setProfileEmail] = useState('')
  const [emailPassword, setEmailPassword] = useState('')
  const [profileSaving, setProfileSaving] = useState(false)
  const [profileSuccess, setProfileSuccess] = useState(false)
  const [profileError, setProfileError] = useState('')

  // Password form state
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [passwordSaving, setPasswordSaving] = useState(false)
  const [passwordSuccess, setPasswordSuccess] = useState(false)
  const [passwordError, setPasswordError] = useState('')

  // Load user data
  useEffect(() => {
    if (user) {
      setProfileName(user.name || '')
      setProfileEmail(user.email || '')
    }
  }, [user])

  // Redirect if not authenticated
  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login')
    }
  }, [authLoading, isAuthenticated, router])

  // Handle profile save
  const handleProfileSave = async () => {
    setProfileSaving(true)
    setProfileError('')
    setProfileSuccess(false)

    const updates: ProfileUpdate = {}
    if (profileName !== (user?.name || '')) {
      updates.name = profileName
    }
    if (profileEmail !== user?.email) {
      updates.email = profileEmail
      updates.current_password = emailPassword
    }

    if (Object.keys(updates).length === 0) {
      setProfileSaving(false)
      return
    }

    const result = await updateProfile(updates)
    setProfileSaving(false)

    if (result.success) {
      setEmailPassword('')
      setProfileSuccess(true)
      setTimeout(() => setProfileSuccess(false), 3000)
    } else {
      setProfileError(result.error || 'Failed to update profile')
    }
  }

  // Handle password change
  const handlePasswordChange = async () => {
    setPasswordSaving(true)
    setPasswordError('')
    setPasswordSuccess(false)

    if (newPassword !== confirmPassword) {
      setPasswordError('New passwords do not match')
      setPasswordSaving(false)
      return
    }

    if (!currentPassword || !newPassword) {
      setPasswordError('Please fill in all password fields')
      setPasswordSaving(false)
      return
    }

    const result = await changePassword({
      current_password: currentPassword,
      new_password: newPassword,
    })
    setPasswordSaving(false)

    if (result.success) {
      setPasswordSuccess(true)
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
      setTimeout(() => setPasswordSuccess(false), 3000)
    } else {
      setPasswordError(result.error || 'Failed to change password')
    }
  }

  // Input styling
  const emailChanged = !!user && profileEmail !== user.email

  const inputClasses = 'w-full px-4 py-3 bg-surface-input border border-oatmeal-400 rounded-xs text-content-primary font-sans transition-colors duration-200 outline-hidden focus:border-obsidian-800 focus:ring-1 focus:ring-sage-700'

  if (authLoading) {
    return (
      <div className="min-h-screen bg-surface-page flex flex-col items-center justify-center gap-4">
        <div className="w-12 h-12 border-4 border-oatmeal-300 border-t-obsidian-800 rounded-full animate-spin" />
        <span className="text-content-secondary font-sans text-sm">Loading profile...</span>
      </div>
    )
  }

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      {/* Main Content */}
      <div className="pt-10 pb-16 px-5 sm:px-10">
        <div className="max-w-2xl mx-auto">
          {/* Header — Sprint 973 (E2): masthead */}
          <PageMasthead
            className="mb-8"
            eyebrow={
              <span className="inline-flex flex-wrap items-center gap-2">
                <Link href="/" className="hover:text-obsidian-800 hover:underline transition-colors">Home</Link>
                <span aria-hidden="true">/</span>
                <span className="text-content-secondary" aria-current="page">Profile Settings</span>
              </span>
            }
            title="Profile Settings"
          >
            <span className="text-base">Manage your personal account information and security settings.</span>
          </PageMasthead>

          {/* Profile Information Section */}
          <Reveal className="mb-10">
            <h2 className="text-xl font-serif font-bold text-content-primary border-b-4 border-obsidian-800 pb-2.5 mb-4">
              Profile Information
            </h2>
            <p className="text-content-secondary text-sm font-sans mb-6">
              Update your display name and email address.
            </p>

            {/* Sprint 203: Pending Email Change Banner */}
            {user?.pending_email && (
              <div className="mb-4 bg-oatmeal-100 border-l-2 border-clay-700 px-3 py-2.5">
                <p className="text-content-primary text-sm font-sans font-medium mb-1">
                  Email Change Pending Verification
                </p>
                <p className="text-content-secondary text-sm font-sans">
                  A verification email has been sent to <span className="font-medium">{user.pending_email}</span>.
                  Your current email will remain active until you verify the new one.
                </p>
              </div>
            )}

            {/* Profile Messages */}
            {profileError && (
              <div className="mb-4 py-2.5 border-y border-clay-700 flex items-start justify-between gap-2" role="alert">
                <p className="text-clay-700 text-sm font-sans">{profileError}</p>
                <button onClick={() => setProfileError('')} className="text-clay-700 hover:text-obsidian-800 shrink-0 rounded-xs focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700" aria-label="Dismiss error">
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" /></svg>
                </button>
              </div>
            )}
            {profileSuccess && (
              <div className="mb-4 py-2.5 border-y border-oatmeal-300" role="status">
                <p className="text-sage-700 text-sm font-sans font-bold">Profile updated successfully!</p>
              </div>
            )}

            {/* Display Name */}
            <div className="mb-4">
              <label htmlFor="profile-name" className="block text-content-secondary font-sans font-medium mb-2">
                Display Name
              </label>
              <input
                id="profile-name"
                type="text"
                value={profileName}
                onChange={(e) => setProfileName(e.target.value)}
                placeholder="Enter your name"
                className={inputClasses}
              />
              <p className="text-content-secondary text-xs mt-1">
                This name will be shown in your workspace greeting.
              </p>
            </div>

            {/* Email */}
            <div className="mb-6">
              <label htmlFor="profile-email" className="block text-content-secondary font-sans font-medium mb-2">
                Email Address
              </label>
              <input
                id="profile-email"
                type="email"
                value={profileEmail}
                onChange={(e) => setProfileEmail(e.target.value)}
                placeholder="your@email.com"
                className={inputClasses}
              />
            </div>

            {/* Current password — required to change the email address (Sprint 847) */}
            {emailChanged && (
              <div className="mb-6">
                <label htmlFor="profile-email-password" className="block text-content-secondary font-sans font-medium mb-2">
                  Current Password
                </label>
                <input
                  id="profile-email-password"
                  type="password"
                  autoComplete="current-password"
                  value={emailPassword}
                  onChange={(e) => setEmailPassword(e.target.value)}
                  placeholder="Enter your current password"
                  className={inputClasses}
                />
                <p className="text-content-secondary text-xs mt-1">
                  Password resets go to your email address, so changing it needs your current password.
                </p>
              </div>
            )}

            {/* Save Button */}
            <button
              onClick={handleProfileSave}
              disabled={profileSaving || (emailChanged && !emailPassword)}
              className="btn-primary px-6 py-2.5 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {profileSaving ? 'Saving...' : 'Save Profile'}
            </button>
          </Reveal>

          {/* Change Password Section */}
          <Reveal delay={0.08} className="mb-10">
            <h2 className="text-xl font-serif font-bold text-content-primary border-b-4 border-obsidian-800 pb-2.5 mb-4">
              Change Password
            </h2>
            <p className="text-content-secondary text-sm font-sans mb-6">
              Update your account password. You'll need to enter your current password to confirm.
            </p>

            {/* Password Messages */}
            {passwordError && (
              <div className="mb-4 py-2.5 border-y border-clay-700 flex items-start justify-between gap-2" role="alert">
                <p className="text-clay-700 text-sm font-sans">{passwordError}</p>
                <button onClick={() => setPasswordError('')} className="text-clay-700 hover:text-obsidian-800 shrink-0 rounded-xs focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700" aria-label="Dismiss error">
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" /></svg>
                </button>
              </div>
            )}
            {passwordSuccess && (
              <div className="mb-4 py-2.5 border-y border-oatmeal-300" role="status">
                <p className="text-sage-700 text-sm font-sans font-bold">Password changed successfully!</p>
              </div>
            )}

            {/* Current Password */}
            <div className="mb-4">
              <label htmlFor="current-password" className="block text-content-secondary font-sans font-medium mb-2">
                Current Password
              </label>
              <input
                id="current-password"
                type="password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                placeholder="Enter current password"
                className={inputClasses}
              />
            </div>

            {/* New Password */}
            <div className="mb-4">
              <label htmlFor="new-password" className="block text-content-secondary font-sans font-medium mb-2">
                New Password
              </label>
              <input
                id="new-password"
                type="password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Enter new password"
                className={inputClasses}
              />
              <p className="text-content-secondary text-xs mt-1">
                Must be at least 8 characters with uppercase, lowercase, number, and special character.
              </p>
            </div>

            {/* Confirm Password */}
            <div className="mb-6">
              <label htmlFor="confirm-new-password" className="block text-content-secondary font-sans font-medium mb-2">
                Confirm New Password
              </label>
              <input
                id="confirm-new-password"
                type="password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Confirm new password"
                className={`${inputClasses} ${
                  confirmPassword && newPassword !== confirmPassword
                    ? 'border-clay-700 focus:border-clay-700'
                    : ''
                }`}
              />
              {confirmPassword && newPassword !== confirmPassword && (
                <p className="text-clay-700 text-xs mt-1">Passwords do not match</p>
              )}
            </div>

            {/* Change Password Button */}
            <button
              onClick={handlePasswordChange}
              disabled={passwordSaving || !currentPassword || !newPassword || newPassword !== confirmPassword}
              className="btn-primary px-6 py-2.5 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {passwordSaving ? 'Changing...' : 'Change Password'}
            </button>
          </Reveal>

          {/* Account Info */}
          <Reveal delay={0.16} className="mb-10">
            <h2 className="text-xl font-serif font-bold text-content-primary border-b-4 border-obsidian-800 pb-2.5 mb-4">
              Account Information
            </h2>
            <div className="space-y-3 text-sm font-sans">
              <div className="flex justify-between">
                <span className="text-content-secondary">Account Status</span>
                <span className={`font-bold ${user?.is_active ? 'text-sage-700' : 'text-clay-700'}`}>
                  {user?.is_active ? 'Active' : 'Inactive'}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-content-secondary">Member Since</span>
                <span className="text-content-secondary">
                  {user?.created_at ? new Date(user.created_at).toLocaleDateString('en-US', {
                    year: 'numeric',
                    month: 'long',
                    day: 'numeric'
                  }) : '-'}
                </span>
              </div>
            </div>
          </Reveal>

          {/* Your data — Sprint 844 */}
          <Reveal delay={0.2}>
            <h2 id="your-data" className="text-xl font-serif font-bold text-content-primary border-b-4 border-obsidian-800 pb-2.5 mb-4">
              Your Data
            </h2>
            <AccountDataSection />
          </Reveal>
        </div>
      </div>
    </main>
  )
}
