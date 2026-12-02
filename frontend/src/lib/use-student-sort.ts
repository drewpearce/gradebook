import { useState } from 'react'

import { loadStudentSort, saveStudentSort, type StudentSort } from '@/lib/student-name'

export function useStudentSort(): [StudentSort, (sort: StudentSort) => void] {
  const [sort, setSort] = useState<StudentSort>(loadStudentSort)
  return [
    sort,
    (next) => {
      setSort(next)
      saveStudentSort(next)
    },
  ]
}
