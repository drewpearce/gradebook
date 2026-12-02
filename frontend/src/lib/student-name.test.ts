import { afterEach, describe, expect, it, vi } from 'vitest'

import { student } from '@/test/builders'

import {
  loadStudentSort,
  saveStudentSort,
  sortStudents,
  studentLabel,
} from './student-name'

const ada = student({ id: '1', first_name: 'Ada', last_name: 'Lovelace' })

describe('studentLabel', () => {
  it('formats by last name', () => {
    expect(studentLabel(ada, 'last')).toBe('Lovelace, Ada')
  })

  it('formats by first name', () => {
    expect(studentLabel(ada, 'first')).toBe('Ada Lovelace')
  })

  it('omits the comma and trailing space when last name is empty', () => {
    const cher = student({ first_name: 'Cher', last_name: '' })
    expect(studentLabel(cher, 'last')).toBe('Cher')
    expect(studentLabel(cher, 'first')).toBe('Cher')
  })
})

describe('sortStudents', () => {
  const list = [
    student({ id: '1', first_name: 'bob', last_name: 'Smith' }),
    student({ id: '2', first_name: 'Zed', last_name: 'adams' }),
    student({ id: '3', first_name: 'Carl', last_name: '' }),
    student({ id: '4', first_name: 'Amy', last_name: 'Smith' }),
  ]
  const names = (sort: 'last' | 'first') =>
    sortStudents(list, sort).map((s) => s.first_name)

  it('sorts by last name, case-insensitively, ties by first name', () => {
    // adams, Carl (no last -> "Carl"), Smith Amy, Smith bob
    expect(names('last')).toEqual(['Zed', 'Carl', 'Amy', 'bob'])
  })

  it('sorts by first name, case-insensitively', () => {
    expect(names('first')).toEqual(['Amy', 'bob', 'Carl', 'Zed'])
  })

  it('does not mutate the input', () => {
    sortStudents(list, 'first')
    expect(list[0].id).toBe('1')
  })
})

describe('student sort storage', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    localStorage.clear()
  })

  it('defaults to last when empty or garbage', () => {
    expect(loadStudentSort()).toBe('last')
    localStorage.setItem('gradebook_student_sort', 'nope')
    expect(loadStudentSort()).toBe('last')
  })

  it('round-trips', () => {
    saveStudentSort('first')
    expect(loadStudentSort()).toBe('first')
  })

  it('defaults to last when storage throws', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    expect(loadStudentSort()).toBe('last')
    expect(() => saveStudentSort('first')).not.toThrow()
  })
})
