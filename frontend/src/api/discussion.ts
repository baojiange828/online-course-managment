import { request } from '@/utils/request'
import type { DiscussionTopicDetail, DiscussionTopicItem, PaginatedData } from '@/types'

export function getCourseTopicsApi(
  courseId: number,
  params?: { chapter_id?: number; keyword?: string; page?: number; page_size?: number }
) {
  return request<PaginatedData<DiscussionTopicItem>>({
    url: `/courses/${courseId}/topics`,
    method: 'get',
    params
  })
}

export function createTopicApi(
  courseId: number,
  data: { chapter_id?: number | null; title: string; content: string }
) {
  return request<DiscussionTopicDetail>({
    url: `/courses/${courseId}/topics`,
    method: 'post',
    data
  })
}

export function getTopicDetailApi(topicId: number) {
  return request<DiscussionTopicDetail>({
    url: `/topics/${topicId}`,
    method: 'get'
  })
}

export function updateTopicApi(
  topicId: number,
  data: Partial<{ chapter_id: number | null; title: string; content: string; is_pinned: boolean }>
) {
  return request<DiscussionTopicDetail>({
    url: `/topics/${topicId}`,
    method: 'put',
    data
  })
}

export function deleteTopicApi(topicId: number) {
  return request<null>({
    url: `/topics/${topicId}`,
    method: 'delete'
  })
}

export function createReplyApi(
  topicId: number,
  data: { parent_reply_id?: number | null; content: string }
) {
  return request<DiscussionTopicDetail>({
    url: `/topics/${topicId}/replies`,
    method: 'post',
    data
  })
}

export function deleteReplyApi(replyId: number) {
  return request<null>({
    url: `/replies/${replyId}`,
    method: 'delete'
  })
}
