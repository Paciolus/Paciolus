import type { MetadataRoute } from 'next'

// Tools with a public guide at /tools/<slug>/guide.
const GUIDES = [
  'ap-testing',
  'ar-aging',
  'bank-rec',
  'book-to-tax',
  'cash-flow-projector',
  'fixed-assets',
  'form-1099',
  'intercompany',
  'inventory-testing',
  'journal-entry-testing',
  'multi-period',
  'payroll-testing',
  'revenue-testing',
  'sod',
  'statistical-sampling',
  'three-way-match',
  'trial-balance',
  'w2-reconciliation',
]

export default function sitemap(): MetadataRoute.Sitemap {
  const baseUrl = 'https://paciolus.com'

  return [
    { url: baseUrl, lastModified: new Date(), changeFrequency: 'weekly', priority: 1.0 },
    { url: `${baseUrl}/about`, lastModified: new Date(), changeFrequency: 'monthly', priority: 0.8 },
    { url: `${baseUrl}/pricing`, lastModified: new Date(), changeFrequency: 'monthly', priority: 0.9 },
    { url: `${baseUrl}/trust`, lastModified: new Date(), changeFrequency: 'monthly', priority: 0.7 },
    { url: `${baseUrl}/approach`, lastModified: new Date(), changeFrequency: 'monthly', priority: 0.7 },
    { url: `${baseUrl}/sources`, lastModified: new Date(), changeFrequency: 'monthly', priority: 0.6 },
    { url: `${baseUrl}/demo`, lastModified: new Date(), changeFrequency: 'monthly', priority: 0.8 },
    { url: `${baseUrl}/contact`, lastModified: new Date(), changeFrequency: 'yearly', priority: 0.6 },
    { url: `${baseUrl}/terms`, lastModified: new Date(), changeFrequency: 'yearly', priority: 0.3 },
    { url: `${baseUrl}/privacy`, lastModified: new Date(), changeFrequency: 'yearly', priority: 0.3 },
    { url: `${baseUrl}/security`, lastModified: new Date(), changeFrequency: 'monthly', priority: 0.4 },
    { url: `${baseUrl}/data-handling`, lastModified: new Date(), changeFrequency: 'monthly', priority: 0.4 },
    { url: `${baseUrl}/subprocessors`, lastModified: new Date(), changeFrequency: 'monthly', priority: 0.4 },
    ...GUIDES.map(slug => ({
      url: `${baseUrl}/tools/${slug}/guide`,
      lastModified: new Date(),
      changeFrequency: 'monthly' as const,
      priority: 0.6,
    })),
    { url: `${baseUrl}/login`, lastModified: new Date(), changeFrequency: 'yearly', priority: 0.5 },
    { url: `${baseUrl}/register`, lastModified: new Date(), changeFrequency: 'yearly', priority: 0.5 },
  ]
}
