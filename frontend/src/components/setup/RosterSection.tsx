import { useEffect, useState, type FormEvent, type ReactNode } from 'react'

import { useGradeLevels } from '@/api/grade-levels'
import type { components } from '@/api/schema'
import { useSubjects } from '@/api/subjects'
import {
  useCreateStudent,
  useDeleteStudent,
  useStudents,
  useUpdateStudent,
} from '@/api/students'
import { ConfirmDialog } from '@/components/setup/ConfirmDialog'
import { DeleteImpact } from '@/components/setup/DeleteImpact'
import { FormDialog } from '@/components/setup/FormDialog'
import { SetupSection } from '@/components/setup/SetupSection'
import {
  SubjectGradeLevelsField,
  describeSubjectGradeLevels,
} from '@/components/setup/SubjectGradeLevelsField'
import { useDialogForm } from '@/components/setup/useDialogForm'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { sortStudents, studentLabel } from '@/lib/student-name'
import { StudentSortSelect } from '@/components/StudentSortSelect'
import { useStudentSort } from '@/lib/use-student-sort'

type Student = components['schemas']['StudentRead']
type GradeLevel = components['schemas']['GradeLevelRead']
type Subject = components['schemas']['SubjectRead']

function StudentDialog({
  classId,
  gradeLevels,
  subjects,
  student,
  trigger,
}: {
  classId: string
  gradeLevels: GradeLevel[]
  subjects: Subject[]
  student?: Student
  trigger: ReactNode
}) {
  const { open, setOpen, pending, error, run } = useDialogForm()
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [gradeLevelId, setGradeLevelId] = useState('')
  const [subjectGradeLevels, setSubjectGradeLevels] = useState<
    components['schemas']['SubjectGradeLevel'][]
  >([])
  const create = useCreateStudent(classId)
  const update = useUpdateStudent()

  useEffect(() => {
    if (open) {
      setFirstName(student?.first_name ?? '')
      setLastName(student?.last_name ?? '')
      setGradeLevelId(student?.grade_level_id ?? gradeLevels[0]?.id ?? '')
      setSubjectGradeLevels(student?.subject_grade_levels ?? [])
    }
  }, [open, student, gradeLevels])

  // Progressive disclosure: only prompt for a Grade Level when there's a choice.
  const showPicker = gradeLevels.length >= 2

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const rows = subjectGradeLevels.filter((r) => r.grade_level_id !== gradeLevelId)
    void run(() => {
      if (student) {
        return update.mutateAsync({
          id: student.id,
          body: {
            first_name: firstName,
            last_name: lastName,
            grade_level_id: gradeLevelId,
            subject_grade_levels: rows,
          },
        })
      }
      return create.mutateAsync({
        first_name: firstName,
        last_name: lastName,
        grade_level_id: gradeLevelId,
        subject_grade_levels: rows,
      })
    })
  }

  return (
    <FormDialog
      open={open}
      onOpenChange={setOpen}
      trigger={trigger}
      title={student ? 'Edit student' : 'Add student'}
      pending={pending}
      submitDisabled={firstName.trim() === '' || gradeLevelId === ''}
      error={error}
      onSubmit={handleSubmit}
    >
      <div className="grid gap-2">
        <Label htmlFor="student-first-name">First name</Label>
        <Input
          id="student-first-name"
          value={firstName}
          onChange={(event) => setFirstName(event.target.value)}
          autoFocus
        />
      </div>
      <div className="grid gap-2">
        <Label htmlFor="student-last-name">Last name (optional)</Label>
        <Input
          id="student-last-name"
          value={lastName}
          onChange={(event) => setLastName(event.target.value)}
        />
      </div>
      {showPicker ? (
        <div className="grid gap-2">
          <Label htmlFor="student-grade-level">Grade level</Label>
          <Select
            id="student-grade-level"
            value={gradeLevelId}
            onChange={(event) => {
              setGradeLevelId(event.target.value)
              setSubjectGradeLevels((rows) =>
                rows.filter((r) => r.grade_level_id !== event.target.value),
              )
            }}
          >
            {gradeLevels.map((level) => (
              <option key={level.id} value={level.id}>
                {level.name}
              </option>
            ))}
          </Select>
        </div>
      ) : null}
      <SubjectGradeLevelsField
        subjects={subjects}
        gradeLevels={gradeLevels}
        homeGradeLevelId={gradeLevelId}
        value={subjectGradeLevels}
        onChange={setSubjectGradeLevels}
      />
    </FormDialog>
  )
}

export function RosterSection({ classId }: { classId: string }) {
  const gradeLevels = useGradeLevels(classId)
  const students = useStudents(classId)
  const subjects = useSubjects(classId).data ?? []
  const remove = useDeleteStudent()
  const levels = gradeLevels.data ?? []
  const [sort, setSort] = useStudentSort()
  const roster = sortStudents(students.data ?? [], sort)
  const showGradeLevel = levels.length >= 2

  function gradeLevelName(id: string): string {
    return levels.find((level) => level.id === id)?.name ?? '—'
  }

  return (
    <SetupSection
      title="Students"
      action={
        <div className="flex items-end gap-2">
          <StudentSortSelect value={sort} onChange={setSort} />
          <StudentDialog
            classId={classId}
            gradeLevels={levels}
            subjects={subjects}
            trigger={
              <Button size="sm" disabled={levels.length === 0}>
                Add
              </Button>
            }
          />
        </div>
      }
    >
      {students.error ? (
        <p className="text-sm text-destructive">Failed to load students.</p>
      ) : levels.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          Add a grade level first, then add students.
        </p>
      ) : roster.length === 0 ? (
        <p className="text-sm text-muted-foreground">No students yet.</p>
      ) : (
        <ul className="divide-y">
          {roster.map((student) => (
            <li key={student.id} className="flex items-center justify-between py-2">
              <span className="text-sm">
                {studentLabel(student, sort)}
                {showGradeLevel ? (
                  <span className="ml-2 text-xs text-muted-foreground">
                    {gradeLevelName(student.grade_level_id)}
                  </span>
                ) : null}
                {student.subject_grade_levels.length > 0 ? (
                  <span className="block text-xs text-muted-foreground">
                    {describeSubjectGradeLevels(
                      student.subject_grade_levels,
                      subjects,
                      levels,
                    )}
                  </span>
                ) : null}
              </span>
              <div className="flex gap-1">
                <StudentDialog
                  classId={classId}
                  gradeLevels={levels}
                  subjects={subjects}
                  student={student}
                  trigger={
                    <Button size="sm" variant="ghost">
                      Edit
                    </Button>
                  }
                />
                <ConfirmDialog
                  trigger={
                    <Button size="sm" variant="ghost">
                      Delete
                    </Button>
                  }
                  title="Delete student?"
                  description={`Remove “${studentLabel(student, sort)}” and their scores.`}
                  details={
                    <DeleteImpact
                      classId={classId}
                      pick={(c) => c.students[student.id] ?? {}}
                      keys={['scores']}
                    />
                  }
                  onConfirm={() => remove.mutateAsync(student.id)}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </SetupSection>
  )
}
