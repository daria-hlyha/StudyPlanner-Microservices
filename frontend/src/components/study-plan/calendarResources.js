import { studyPlanApi } from '../../api/studyPlan.js'

export const calendarResources = {
  class: { label: 'Навчальне заняття', get: studyPlanApi.getClass, update: studyPlanApi.updateClass, remove: studyPlanApi.deleteClass, warning: 'Пов’язані важливі події також буде видалено.' },
  session: { label: 'Навчальна сесія', get: studyPlanApi.getSession, update: studyPlanApi.updateSession, remove: studyPlanApi.deleteSession },
  event: { label: 'Важлива подія', get: studyPlanApi.getEvent, update: studyPlanApi.updateEvent, remove: studyPlanApi.deleteEvent },
  task: { label: 'Навчальне завдання', get: studyPlanApi.getTask, update: studyPlanApi.updateTask, remove: studyPlanApi.deleteTask, warning: 'Пов’язані сесії та події також буде видалено.' },
}
