import type { components } from '@/api/schema'

type Student = components['schemas']['StudentRead']
type NameParts = Pick<Student, 'first_name' | 'last_name'>

export type StudentSort = 'last' | 'first'

const STORAGE_KEY = 'gradebook_student_sort'

export function studentLabel(student: NameParts, sort: StudentSort): string {
  const first = student.first_name.trim()
  const last = student.last_name.trim()
  if (sort === 'last') {
    return last ? `${last}, ${first}` : first
  }
  return `${first} ${last}`.trim()
}

const compare = (a: string, b: string) =>
  a.localeCompare(b, undefined, { sensitivity: 'base' })

export function compareStudents(sort: StudentSort) {
  return (a: Student, b: Student): number => {
    // A student with no last name sorts by their first name in last-name order.
    const aLast = a.last_name.trim() || a.first_name
    const bLast = b.last_name.trim() || b.first_name
    const byName =
      sort === 'last'
        ? compare(aLast, bLast) || compare(a.first_name, b.first_name)
        : compare(a.first_name, b.first_name) || compare(a.last_name, b.last_name)
    return byName || compare(a.id, b.id)
  }
}

export function sortStudents(students: Student[], sort: StudentSort): Student[] {
  return [...students].sort(compareStudents(sort))
}

export function loadStudentSort(): StudentSort {
  try {
    const value = localStorage.getItem(STORAGE_KEY)
    return value === 'first' ? 'first' : 'last'
  } catch {
    return 'last'
  }
}

export function saveStudentSort(sort: StudentSort): void {
  try {
    localStorage.setItem(STORAGE_KEY, sort)
  } catch {
    // Storage unavailable: the choice just won't persist.
  }
}
