import { useId } from 'react'

import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import type { StudentSort } from '@/lib/student-name'

export function StudentSortSelect({
  value,
  onChange,
}: {
  value: StudentSort
  onChange: (sort: StudentSort) => void
}) {
  const id = useId()
  return (
    <div className="grid gap-2">
      <Label htmlFor={id}>Sort by</Label>
      <Select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value as StudentSort)}
      >
        <option value="last">Last name</option>
        <option value="first">First name</option>
      </Select>
    </div>
  )
}
