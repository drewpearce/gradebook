import { useState } from 'react'

import type { components } from '@/api/schema'
import { Button } from '@/components/ui/button'
import { Select } from '@/components/ui/select'

type Subject = components['schemas']['SubjectRead']
type GradeLevel = components['schemas']['GradeLevelRead']
type Row = components['schemas']['SubjectGradeLevel']

/** "Reading: 2nd, Writing: 2nd" — in `subjects` order; unknown subjects are skipped. */
// oxlint-disable-next-line react/only-export-components -- describeSubjectGradeLevels is shared with RosterSection's roster line
export function describeSubjectGradeLevels(
  rows: Row[],
  subjects: Subject[],
  gradeLevels: GradeLevel[],
): string {
  return subjects
    .flatMap((subject) => {
      const row = rows.find((r) => r.subject_id === subject.id)
      const level = row && gradeLevels.find((g) => g.id === row.grade_level_id)
      return level ? [`${subject.name}: ${level.name}`] : []
    })
    .join(', ')
}

const linkClass =
  'text-sm text-primary underline-offset-4 hover:underline disabled:opacity-50'

export function SubjectGradeLevelsField({
  subjects,
  gradeLevels,
  homeGradeLevelId,
  value,
  onChange,
}: {
  subjects: Subject[]
  gradeLevels: GradeLevel[]
  homeGradeLevelId: string
  value: Row[]
  onChange: (next: Row[]) => void
}) {
  const [open, setOpen] = useState(false)
  if (gradeLevels.length < 2 || subjects.length === 0) return null

  const levelOptions = gradeLevels.filter((g) => g.id !== homeGradeLevelId)
  const used = new Set(value.map((r) => r.subject_id))
  const nextSubject = subjects.find((s) => !used.has(s.id))

  if (!open) {
    const summary = describeSubjectGradeLevels(value, subjects, gradeLevels)
    return summary === '' ? (
      <button type="button" className={linkClass} onClick={() => setOpen(true)}>
        Different grade level for a subject?
      </button>
    ) : (
      <p className="text-sm">
        <span>{summary}</span> ·{' '}
        <button type="button" className={linkClass} onClick={() => setOpen(true)}>
          Edit
        </button>
      </p>
    )
  }

  function patch(index: number, change: Partial<Row>) {
    onChange(value.map((r, i) => (i === index ? { ...r, ...change } : r)))
  }

  return (
    <div className="grid gap-2">
      <p className="text-sm font-medium">Grade level by subject</p>
      {value.map((row, index) => (
        <div key={index} className="flex gap-2">
          <Select
            aria-label="Subject"
            value={row.subject_id}
            onChange={(e) => patch(index, { subject_id: e.target.value })}
          >
            {subjects
              .filter((s) => s.id === row.subject_id || !used.has(s.id))
              .map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
          </Select>
          <Select
            aria-label="Grade level"
            value={row.grade_level_id}
            onChange={(e) => patch(index, { grade_level_id: e.target.value })}
          >
            {levelOptions.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </Select>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => onChange(value.filter((_, i) => i !== index))}
          >
            Remove
          </Button>
        </div>
      ))}
      <div>
        <button
          type="button"
          className={linkClass}
          disabled={!nextSubject}
          onClick={() =>
            nextSubject &&
            onChange([
              ...value,
              { subject_id: nextSubject.id, grade_level_id: levelOptions[0].id },
            ])
          }
        >
          + Add subject
        </button>
      </div>
    </div>
  )
}
