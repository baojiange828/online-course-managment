-- ============================================================================
-- 《在线课程管理系统设计与实现》数据库建库与建表脚本（26 表 3NF 重构版）
-- 文件: 01_schema.sql
-- 目标数据库: MySQL 8.0+ (InnoDB / utf8mb4 / utf8mb4_0900_ai_ci)
-- 说明:
--   1. 采用「统一账号基础表(users) + 学生档案表(students) / 教师档案表(teachers)
--      + 专业目录表(majors) / 行政班级表(classes)」的 3NF 规范设计，共 26 张表。
--   2. users.username 允许重复（普通索引），全局唯一登录标识为 user_code
--      （学生为 6 位纯数字学号，教师与管理员为 8 位纯数字工号）。
--   3. students.class_id 外键参照 classes.id，classes.major_id 外键参照 majors.id。
-- ============================================================================

SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS `online_course_mgmt`
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_0900_ai_ci;

USE `online_course_mgmt`;

-- ============================================================================
-- 一、教务字典与用户权限域（8 张表）
-- ============================================================================

-- 1. 专业目录表（majors）
CREATE TABLE IF NOT EXISTS `majors` (
    `id`             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '专业编号',
    `discipline`     VARCHAR(50) NOT NULL COMMENT '学科大类（如工学、理学、管理学）',
    `major_category` VARCHAR(80) NOT NULL COMMENT '专业类（如计算机类、电子信息类、数学类）',
    `name`           VARCHAR(100) NOT NULL COMMENT '具体专业名称',
    `code`           VARCHAR(32) NOT NULL COMMENT '教育部专业代码',
    `sort_order`     INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '排序号',
    `is_active`      TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用：0停用，1启用',
    `created_at`     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_majors_name` (`name`),
    UNIQUE KEY `uk_majors_code` (`code`),
    KEY `idx_majors_tree` (`discipline`, `major_category`, `sort_order`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='专业目录表';

-- 2. 行政班级表（classes）
CREATE TABLE IF NOT EXISTS `classes` (
    `id`         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '班级编号',
    `major_id`   BIGINT UNSIGNED NOT NULL COMMENT '所属专业编号',
    `name`       VARCHAR(50) NOT NULL COMMENT '班级名称（如计科2201）',
    `grade_year` SMALLINT UNSIGNED NOT NULL COMMENT '年级年份（如2022）',
    `is_active`  TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用：0停用，1启用',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_classes_name` (`name`),
    KEY `idx_classes_major_grade` (`major_id`, `grade_year`),
    CONSTRAINT `fk_classes_major` FOREIGN KEY (`major_id`) REFERENCES `majors` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='行政班级表';

-- 3. 统一账号基础表（users）
CREATE TABLE IF NOT EXISTS `users` (
    `id`            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '用户编号',
    `user_code`     VARCHAR(16) NOT NULL COMMENT '全局唯一登录凭证（学生6位纯数字学号，教师/管理员8位纯数字工号）',
    `username`      VARCHAR(50) NOT NULL COMMENT '用户昵称/用户名（允许重复，2至20位中英文数字下划线）',
    `password_hash` VARCHAR(255) NOT NULL COMMENT 'Bcrypt加盐密码哈希',
    `real_name`     VARCHAR(50) NOT NULL COMMENT '真实姓名',
    `role`          ENUM('admin', 'teacher', 'student') NOT NULL DEFAULT 'student' COMMENT '用户角色',
    `email`         VARCHAR(100) DEFAULT NULL COMMENT '电子邮箱',
    `phone`         VARCHAR(20) DEFAULT NULL COMMENT '手机号码',
    `is_active`     TINYINT(1) NOT NULL DEFAULT 1 COMMENT '账号启用状态：0禁用，1启用',
    `created_at`    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at`    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_users_user_code` (`user_code`),
    KEY `idx_users_username` (`username`),
    KEY `idx_users_role_active` (`role`, `is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='统一账号基础表';

-- 4. 学生档案表（students，1:1 绑定学生账号，外键关联班级表）
CREATE TABLE IF NOT EXISTS `students` (
    `user_id`         BIGINT UNSIGNED NOT NULL COMMENT '关联用户编号（主键兼外键）',
    `student_no`      CHAR(6) NOT NULL COMMENT '6位纯数字学号',
    `class_id`        BIGINT UNSIGNED NOT NULL COMMENT '所属行政班级编号',
    `enrollment_year` SMALLINT UNSIGNED DEFAULT NULL COMMENT '入学年份',
    `created_at`      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at`      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`user_id`),
    UNIQUE KEY `uk_students_student_no` (`student_no`),
    KEY `idx_students_class` (`class_id`),
    CONSTRAINT `fk_students_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_students_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生档案表';

-- 5. 教师档案表（teachers，1:1 绑定教师账号，可选外键关联专业表）
CREATE TABLE IF NOT EXISTS `teachers` (
    `user_id`    BIGINT UNSIGNED NOT NULL COMMENT '关联用户编号（主键兼外键）',
    `teacher_no` CHAR(8) NOT NULL COMMENT '8位纯数字工号',
    `major_id`   BIGINT UNSIGNED DEFAULT NULL COMMENT '所属专业方向编号（选填）',
    `title`      VARCHAR(50) DEFAULT NULL COMMENT '职称（如教授、副教授、讲师）',
    `department` VARCHAR(100) DEFAULT NULL COMMENT '所属院系',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`user_id`),
    UNIQUE KEY `uk_teachers_teacher_no` (`teacher_no`),
    KEY `idx_teachers_major` (`major_id`),
    CONSTRAINT `fk_teachers_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_teachers_major` FOREIGN KEY (`major_id`) REFERENCES `majors` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教师档案表';

-- 6. 课程信息表（courses）
CREATE TABLE IF NOT EXISTS `courses` (
    `id`               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '课程编号',
    `course_code`      VARCHAR(32) NOT NULL COMMENT '课程代码，如CS101',
    `title`            VARCHAR(150) NOT NULL COMMENT '课程名称',
    `description`      TEXT DEFAULT NULL COMMENT '课程简介',
    `syllabus_content` MEDIUMTEXT DEFAULT NULL COMMENT '教学大纲Markdown（含AI备课导入）',
    `target_majors`    JSON DEFAULT NULL COMMENT '适用专业列表JSON数组',
    `tags`             JSON DEFAULT NULL COMMENT '课程标签列表JSON数组',
    `prerequisite_ids` JSON DEFAULT NULL COMMENT '前置课程编号列表JSON整数数组',
    `credit`           DECIMAL(3, 1) NOT NULL DEFAULT 2.0 COMMENT '课程学分（0.5至20.0）',
    `total_hours`      SMALLINT UNSIGNED NOT NULL DEFAULT 32 COMMENT '计划总学时（1至500）',
    `status`           ENUM('draft', 'published', 'archived') NOT NULL DEFAULT 'published' COMMENT '课程状态',
    `created_by`       BIGINT UNSIGNED NOT NULL COMMENT '创建人编号',
    `created_at`       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at`       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_courses_code` (`course_code`),
    KEY `idx_courses_status_title` (`status`, `title`),
    KEY `idx_courses_created_by` (`created_by`),
    CONSTRAINT `fk_courses_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='课程信息表';

-- 7. 课程教师关联表（course_teachers）
CREATE TABLE IF NOT EXISTS `course_teachers` (
    `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '关联记录编号',
    `course_id`   BIGINT UNSIGNED NOT NULL COMMENT '课程编号',
    `teacher_id`  BIGINT UNSIGNED NOT NULL COMMENT '任课教师编号',
    `is_lead`     TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否主讲教师：0协同教师，1主讲教师',
    `assigned_by` BIGINT UNSIGNED NOT NULL COMMENT '分配操作人编号（管理员）',
    `assigned_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '分配时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_course_teachers_course_teacher` (`course_id`, `teacher_id`),
    KEY `idx_course_teachers_teacher` (`teacher_id`),
    KEY `idx_course_teachers_assigned_by` (`assigned_by`),
    CONSTRAINT `fk_course_teachers_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_course_teachers_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`user_id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_course_teachers_assigned_by` FOREIGN KEY (`assigned_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='课程教师关联表';

-- 8. 学生选课授权表（course_enrollments）
CREATE TABLE IF NOT EXISTS `course_enrollments` (
    `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '选课记录编号',
    `course_id`   BIGINT UNSIGNED NOT NULL COMMENT '课程编号',
    `student_id`  BIGINT UNSIGNED NOT NULL COMMENT '学生编号',
    `status`      ENUM('pending', 'enrolled', 'rejected') NOT NULL DEFAULT 'pending' COMMENT '选课授权状态',
    `final_score` DECIMAL(5, 2) DEFAULT NULL COMMENT '课程综合成绩（0.00至100.00）',
    `enrolled_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '申请或注册时间',
    `approved_by` BIGINT UNSIGNED DEFAULT NULL COMMENT '审核管理员编号',
    `approved_at` DATETIME DEFAULT NULL COMMENT '审核通过时间',
    `updated_at`  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_course_enrollments_course_stu` (`course_id`, `student_id`),
    KEY `idx_course_enrollments_stu_status` (`student_id`, `status`),
    KEY `idx_course_enrollments_course_status` (`course_id`, `status`),
    KEY `idx_course_enrollments_approved_by` (`approved_by`),
    CONSTRAINT `fk_course_enrollments_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_course_enrollments_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`user_id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_course_enrollments_approved_by` FOREIGN KEY (`approved_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生选课授权表';

-- ============================================================================
-- 二、课程结构与教学资源域（4 张表）
-- ============================================================================

-- 9. 课程章节表（chapters）
CREATE TABLE IF NOT EXISTS `chapters` (
    `id`         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '章节编号',
    `course_id`  BIGINT UNSIGNED NOT NULL COMMENT '所属课程编号',
    `parent_id`  BIGINT UNSIGNED DEFAULT NULL COMMENT '父章节编号，顶层为NULL',
    `title`      VARCHAR(150) NOT NULL COMMENT '章节标题',
    `week_no`    TINYINT UNSIGNED DEFAULT NULL COMMENT '授课周次（1至30）',
    `summary`    TEXT DEFAULT NULL COMMENT '章节简介与学习目标',
    `sort_order` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '排序号，升序展示',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_chapters_course_sort` (`course_id`, `sort_order`),
    KEY `idx_chapters_parent` (`parent_id`),
    CONSTRAINT `fk_chapters_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_chapters_parent` FOREIGN KEY (`parent_id`) REFERENCES `chapters` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='课程章节表';

-- 10. 知识点表（knowledge_points）
CREATE TABLE IF NOT EXISTS `knowledge_points` (
    `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '知识点编号',
    `course_id`   BIGINT UNSIGNED NOT NULL COMMENT '所属课程编号',
    `chapter_id`  BIGINT UNSIGNED NOT NULL COMMENT '所属章节编号',
    `name`        VARCHAR(150) NOT NULL COMMENT '知识点名称',
    `description` TEXT DEFAULT NULL COMMENT '知识点说明与考察要点',
    `difficulty`  ENUM('easy', 'medium', 'hard') NOT NULL DEFAULT 'medium' COMMENT '难度等级',
    `sort_order`  INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '排序号',
    `created_at`  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_knowledge_points_ch_name` (`chapter_id`, `name`),
    KEY `idx_knowledge_points_course` (`course_id`, `chapter_id`, `sort_order`),
    CONSTRAINT `fk_knowledge_points_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_knowledge_points_chapter` FOREIGN KEY (`chapter_id`) REFERENCES `chapters` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='知识点表';

-- 11. 教学资源表（course_resources）
CREATE TABLE IF NOT EXISTS `course_resources` (
    `id`                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '资源编号',
    `course_id`          BIGINT UNSIGNED NOT NULL COMMENT '所属课程编号',
    `chapter_id`         BIGINT UNSIGNED NOT NULL COMMENT '所属章节编号',
    `knowledge_point_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '关联知识点编号',
    `title`              VARCHAR(200) NOT NULL COMMENT '资源标题',
    `resource_type`      ENUM('syllabus', 'handout', 'slide', 'audio', 'video', 'other') NOT NULL DEFAULT 'handout' COMMENT '资源类型',
    `file_name`          VARCHAR(255) NOT NULL COMMENT '原始文件名（含扩展名）',
    `file_path`          VARCHAR(500) NOT NULL COMMENT '磁盘相对路径（相对uploads目录）',
    `file_size`          BIGINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '文件大小（字节）',
    `mime_type`          VARCHAR(100) NOT NULL DEFAULT 'application/octet-stream' COMMENT '标准MIME类型',
    `transcript_text`    MEDIUMTEXT DEFAULT NULL COMMENT '音视频讲稿或字幕文本（供向量化入库）',
    `vector_status`      ENUM('pending', 'indexed', 'failed', 'not_applicable') NOT NULL DEFAULT 'pending' COMMENT '向量化索引状态',
    `uploaded_by`        BIGINT UNSIGNED NOT NULL COMMENT '上传教师编号',
    `created_at`         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at`         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_course_resources_course_ch` (`course_id`, `chapter_id`, `resource_type`),
    KEY `idx_course_resources_kp` (`knowledge_point_id`),
    KEY `idx_course_resources_vector` (`course_id`, `vector_status`),
    KEY `idx_course_resources_uploader` (`uploaded_by`),
    KEY `idx_course_resources_chapter` (`chapter_id`),
    CONSTRAINT `fk_course_resources_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_course_resources_chapter` FOREIGN KEY (`chapter_id`) REFERENCES `chapters` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_course_resources_kp` FOREIGN KEY (`knowledge_point_id`) REFERENCES `knowledge_points` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_course_resources_uploader` FOREIGN KEY (`uploaded_by`) REFERENCES `teachers` (`user_id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教学资源表';

-- 12. 学生资源学习进度表（student_resource_progress）
CREATE TABLE IF NOT EXISTS `student_resource_progress` (
    `id`                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '进度记录编号',
    `student_id`        BIGINT UNSIGNED NOT NULL COMMENT '学生编号',
    `course_id`         BIGINT UNSIGNED NOT NULL COMMENT '所属课程编号',
    `resource_id`       BIGINT UNSIGNED NOT NULL COMMENT '教学资源编号',
    `is_completed`      TINYINT(1) NOT NULL DEFAULT 0 COMMENT '完成状态：0未完成，1已完成',
    `last_position_sec` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '音视频播放断点秒数',
    `completed_at`      DATETIME DEFAULT NULL COMMENT '标记完成时间',
    `updated_at`        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_srp_stu_res` (`student_id`, `resource_id`),
    KEY `idx_srp_stu_course` (`student_id`, `course_id`, `is_completed`),
    KEY `idx_srp_course` (`course_id`),
    KEY `idx_srp_resource` (`resource_id`),
    CONSTRAINT `fk_srp_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`user_id`) ON DELETE CASCADE,
    CONSTRAINT `fk_srp_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_srp_resource` FOREIGN KEY (`resource_id`) REFERENCES `course_resources` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生资源学习进度表';

-- ============================================================================
-- 三、作业与智能评阅域（3 张表）
-- ============================================================================

-- 13. 作业布置表（homeworks）
CREATE TABLE IF NOT EXISTS `homeworks` (
    `id`                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '作业编号',
    `course_id`          BIGINT UNSIGNED NOT NULL COMMENT '所属课程编号',
    `chapter_id`         BIGINT UNSIGNED DEFAULT NULL COMMENT '所属章节编号',
    `knowledge_point_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '核心知识点编号',
    `title`              VARCHAR(200) NOT NULL COMMENT '作业标题',
    `description`        MEDIUMTEXT NOT NULL COMMENT '作业要求描述（Markdown）',
    `reference_answer`   MEDIUMTEXT DEFAULT NULL COMMENT '参考答案',
    `grading_rubric`     TEXT DEFAULT NULL COMMENT '评分标准与扣分细则',
    `max_score`          DECIMAL(5, 2) NOT NULL DEFAULT 100.00 COMMENT '作业满分（1.00至100.00）',
    `allow_attachment`   TINYINT(1) NOT NULL DEFAULT 1 COMMENT '允许上传附件：0仅文本，1文本加附件双模式',
    `deadline_at`        DATETIME NOT NULL COMMENT '截止提交时间',
    `created_by`         BIGINT UNSIGNED NOT NULL COMMENT '布置教师编号',
    `created_at`         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at`         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_homeworks_course_deadline` (`course_id`, `deadline_at`),
    KEY `idx_homeworks_chapter` (`chapter_id`),
    KEY `idx_homeworks_kp` (`knowledge_point_id`),
    KEY `idx_homeworks_creator` (`created_by`),
    CONSTRAINT `fk_homeworks_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_homeworks_chapter` FOREIGN KEY (`chapter_id`) REFERENCES `chapters` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_homeworks_kp` FOREIGN KEY (`knowledge_point_id`) REFERENCES `knowledge_points` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_homeworks_creator` FOREIGN KEY (`created_by`) REFERENCES `teachers` (`user_id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='作业布置表';

-- 14. 作业提交表（homework_submissions）
CREATE TABLE IF NOT EXISTS `homework_submissions` (
    `id`              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '提交记录编号',
    `homework_id`     BIGINT UNSIGNED NOT NULL COMMENT '所属作业编号',
    `student_id`      BIGINT UNSIGNED NOT NULL COMMENT '提交学生编号',
    `content_text`    MEDIUMTEXT DEFAULT NULL COMMENT '在线文本或代码作答内容',
    `attachment_name` VARCHAR(255) DEFAULT NULL COMMENT '附件原始文件名（DOCX/PDF/TXT/MD）',
    `attachment_path` VARCHAR(500) DEFAULT NULL COMMENT '附件磁盘相对路径',
    `extracted_text`  MEDIUMTEXT DEFAULT NULL COMMENT '附件提取纯文本缓存（脱敏后送AI）',
    `status`          ENUM('submitted', 'ai_grading', 'ai_draft', 'published') NOT NULL DEFAULT 'submitted' COMMENT '批改状态',
    `final_score`     DECIMAL(5, 2) DEFAULT NULL COMMENT '最终得分',
    `teacher_comment` TEXT DEFAULT NULL COMMENT '教师最终评语',
    `graded_by`       BIGINT UNSIGNED DEFAULT NULL COMMENT '批改教师编号',
    `submit_count`    SMALLINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '累计提交次数',
    `submitted_at`    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '最近提交时间',
    `published_at`    DATETIME DEFAULT NULL COMMENT '成绩发布时间',
    `updated_at`      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_homework_submissions_hw_stu` (`homework_id`, `student_id`),
    KEY `idx_homework_submissions_hw_status` (`homework_id`, `status`),
    KEY `idx_homework_submissions_stu` (`student_id`, `status`),
    KEY `idx_homework_submissions_grader` (`graded_by`),
    CONSTRAINT `fk_homework_submissions_hw` FOREIGN KEY (`homework_id`) REFERENCES `homeworks` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_homework_submissions_stu` FOREIGN KEY (`student_id`) REFERENCES `students` (`user_id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_homework_submissions_grader` FOREIGN KEY (`graded_by`) REFERENCES `teachers` (`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='作业提交表';

-- 15. AI智能预评记录表（ai_grading_records）
CREATE TABLE IF NOT EXISTS `ai_grading_records` (
    `id`                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '预评记录编号',
    `submission_id`     BIGINT UNSIGNED NOT NULL COMMENT '关联作业提交编号',
    `model_name`        VARCHAR(80) NOT NULL COMMENT '调用模型名称，如deepseek-chat',
    `suggested_score`   DECIMAL(5, 2) NOT NULL COMMENT 'AI建议得分',
    `deduction_details` JSON NOT NULL COMMENT '分项扣分点明细JSON数组',
    `suggested_comment` TEXT NOT NULL COMMENT 'AI建议评语',
    `review_status`     ENUM('pending_review', 'approved', 'modified', 'rejected') NOT NULL DEFAULT 'pending_review' COMMENT '教师复核状态',
    `reviewed_by`       BIGINT UNSIGNED DEFAULT NULL COMMENT '复核教师编号',
    `reviewed_score`    DECIMAL(5, 2) DEFAULT NULL COMMENT '教师复核确认得分',
    `review_note`       TEXT DEFAULT NULL COMMENT '教师复核说明或最终评语',
    `created_at`        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '预评生成时间',
    `reviewed_at`       DATETIME DEFAULT NULL COMMENT '教师复核时间',
    PRIMARY KEY (`id`),
    KEY `idx_ai_grading_sub_status` (`submission_id`, `review_status`),
    KEY `idx_ai_grading_reviewer` (`reviewed_by`),
    CONSTRAINT `fk_ai_grading_submission` FOREIGN KEY (`submission_id`) REFERENCES `homework_submissions` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_ai_grading_reviewer` FOREIGN KEY (`reviewed_by`) REFERENCES `teachers` (`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='AI智能预评记录表';

-- ============================================================================
-- 四、在线测验与错题诊断域（6 张表）
-- ============================================================================

-- 16. 测验题库表（question_bank）
CREATE TABLE IF NOT EXISTS `question_bank` (
    `id`                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '题目编号',
    `course_id`          BIGINT UNSIGNED NOT NULL COMMENT '所属课程编号',
    `chapter_id`         BIGINT UNSIGNED NOT NULL COMMENT '所属章节编号',
    `knowledge_point_id` BIGINT UNSIGNED NOT NULL COMMENT '关联知识点编号',
    `question_type`      ENUM('single_choice', 'multi_choice', 'true_false', 'short_answer') NOT NULL DEFAULT 'single_choice' COMMENT '题目类型',
    `stem`               TEXT NOT NULL COMMENT '题干内容（Markdown）',
    `options_json`       JSON DEFAULT NULL COMMENT '题目选项集合（简答题可NULL）',
    `answer_json`        JSON NOT NULL COMMENT '标准答案集合JSON',
    `analysis`           TEXT DEFAULT NULL COMMENT '题目解析',
    `difficulty`         ENUM('easy', 'medium', 'hard') NOT NULL DEFAULT 'medium' COMMENT '难度等级',
    `created_by`         BIGINT UNSIGNED NOT NULL COMMENT '录入教师编号',
    `created_at`         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at`         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_question_bank_course_kp` (`course_id`, `knowledge_point_id`, `question_type`, `difficulty`),
    KEY `idx_question_bank_chapter` (`chapter_id`),
    KEY `idx_question_bank_kp` (`knowledge_point_id`),
    KEY `idx_question_bank_creator` (`created_by`),
    CONSTRAINT `fk_question_bank_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_question_bank_chapter` FOREIGN KEY (`chapter_id`) REFERENCES `chapters` (`id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_question_bank_kp` FOREIGN KEY (`knowledge_point_id`) REFERENCES `knowledge_points` (`id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_question_bank_creator` FOREIGN KEY (`created_by`) REFERENCES `teachers` (`user_id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='测验题库表';

-- 17. 测验试卷表（quizzes）
CREATE TABLE IF NOT EXISTS `quizzes` (
    `id`               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '试卷编号',
    `course_id`        BIGINT UNSIGNED NOT NULL COMMENT '所属课程编号',
    `chapter_id`       BIGINT UNSIGNED DEFAULT NULL COMMENT '所属章节编号（综合测验可NULL）',
    `title`            VARCHAR(200) NOT NULL COMMENT '测验标题',
    `description`      TEXT DEFAULT NULL COMMENT '测验说明',
    `start_at`         DATETIME NOT NULL COMMENT '开放开始时间',
    `end_at`           DATETIME NOT NULL COMMENT '开放结束时间',
    `duration_minutes` SMALLINT UNSIGNED NOT NULL DEFAULT 60 COMMENT '限时分钟数（5至240）',
    `total_score`      DECIMAL(5, 2) NOT NULL DEFAULT 100.00 COMMENT '试卷总分（1.00至200.00）',
    `max_attempts`     TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '最大作答次数（1至10，默认1次）',
    `status`           ENUM('draft', 'published', 'closed') NOT NULL DEFAULT 'draft' COMMENT '试卷状态',
    `created_by`       BIGINT UNSIGNED NOT NULL COMMENT '创建教师编号',
    `created_at`       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at`       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_quizzes_course_status_time` (`course_id`, `status`, `start_at`, `end_at`),
    KEY `idx_quizzes_chapter` (`chapter_id`),
    KEY `idx_quizzes_creator` (`created_by`),
    CONSTRAINT `fk_quizzes_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_quizzes_chapter` FOREIGN KEY (`chapter_id`) REFERENCES `chapters` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_quizzes_creator` FOREIGN KEY (`created_by`) REFERENCES `teachers` (`user_id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='测验试卷表';

-- 18. 试卷题目关联表（quiz_questions）
CREATE TABLE IF NOT EXISTS `quiz_questions` (
    `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '关联记录编号',
    `quiz_id`     BIGINT UNSIGNED NOT NULL COMMENT '试卷编号',
    `question_id` BIGINT UNSIGNED NOT NULL COMMENT '题目编号',
    `score`       DECIMAL(5, 2) NOT NULL DEFAULT 5.00 COMMENT '该题分值',
    `sort_order`  SMALLINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '题序编号',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_quiz_questions_quiz_q` (`quiz_id`, `question_id`),
    KEY `idx_quiz_questions_quiz_sort` (`quiz_id`, `sort_order`),
    KEY `idx_quiz_questions_q` (`question_id`),
    CONSTRAINT `fk_quiz_questions_quiz` FOREIGN KEY (`quiz_id`) REFERENCES `quizzes` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_quiz_questions_question` FOREIGN KEY (`question_id`) REFERENCES `question_bank` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='试卷题目关联表';

-- 19. 测验作答记录表（quiz_attempts）
CREATE TABLE IF NOT EXISTS `quiz_attempts` (
    `id`               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '作答记录编号',
    `quiz_id`          BIGINT UNSIGNED NOT NULL COMMENT '试卷编号',
    `student_id`       BIGINT UNSIGNED NOT NULL COMMENT '作答学生编号',
    `attempt_no`       TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '作答次数序号',
    `status`           ENUM('in_progress', 'submitted', 'graded') NOT NULL DEFAULT 'in_progress' COMMENT '判分状态',
    `objective_score`  DECIMAL(5, 2) NOT NULL DEFAULT 0.00 COMMENT '客观题得分',
    `subjective_score` DECIMAL(5, 2) NOT NULL DEFAULT 0.00 COMMENT '主观题得分',
    `total_score`      DECIMAL(5, 2) NOT NULL DEFAULT 0.00 COMMENT '测验总得分',
    `started_at`       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '开始作答时间',
    `submitted_at`     DATETIME DEFAULT NULL COMMENT '交卷时间',
    `graded_by`        BIGINT UNSIGNED DEFAULT NULL COMMENT '判分教师编号',
    `graded_at`        DATETIME DEFAULT NULL COMMENT '判分完成时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_quiz_attempts_quiz_stu_no` (`quiz_id`, `student_id`, `attempt_no`),
    KEY `idx_quiz_attempts_quiz_status` (`quiz_id`, `status`),
    KEY `idx_quiz_attempts_stu_status` (`student_id`, `status`),
    KEY `idx_quiz_attempts_grader` (`graded_by`),
    CONSTRAINT `fk_quiz_attempts_quiz` FOREIGN KEY (`quiz_id`) REFERENCES `quizzes` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_quiz_attempts_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`user_id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_quiz_attempts_grader` FOREIGN KEY (`graded_by`) REFERENCES `teachers` (`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='测验作答记录表';

-- 20. 测验答题明细表（quiz_answers）
CREATE TABLE IF NOT EXISTS `quiz_answers` (
    `id`                  BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '答题明细编号',
    `attempt_id`          BIGINT UNSIGNED NOT NULL COMMENT '作答记录编号',
    `question_id`         BIGINT UNSIGNED NOT NULL COMMENT '题目编号',
    `student_answer_json` JSON DEFAULT NULL COMMENT '学生作答内容JSON',
    `is_correct`          TINYINT(1) DEFAULT NULL COMMENT '是否答对：0错误，1正确，NULL待人工判分',
    `score`               DECIMAL(5, 2) NOT NULL DEFAULT 0.00 COMMENT '该题得分',
    `teacher_feedback`    TEXT DEFAULT NULL COMMENT '教师批改反馈',
    `updated_at`          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_quiz_answers_attempt_q` (`attempt_id`, `question_id`),
    KEY `idx_quiz_answers_q_correct` (`question_id`, `is_correct`),
    CONSTRAINT `fk_quiz_answers_attempt` FOREIGN KEY (`attempt_id`) REFERENCES `quiz_attempts` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_quiz_answers_question` FOREIGN KEY (`question_id`) REFERENCES `question_bank` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='测验答题明细表';

-- 21. 学生错题本表（wrong_questions）
CREATE TABLE IF NOT EXISTS `wrong_questions` (
    `id`                     BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '错题记录编号',
    `student_id`             BIGINT UNSIGNED NOT NULL COMMENT '学生编号',
    `course_id`              BIGINT UNSIGNED NOT NULL COMMENT '所属课程编号',
    `knowledge_point_id`     BIGINT UNSIGNED NOT NULL COMMENT '关联知识点编号',
    `question_id`            BIGINT UNSIGNED NOT NULL COMMENT '错题题目编号',
    `source_type`            ENUM('quiz', 'practice') NOT NULL DEFAULT 'quiz' COMMENT '错题来源类型',
    `last_wrong_answer_json` JSON DEFAULT NULL COMMENT '最近错误作答JSON',
    `wrong_count`            INT UNSIGNED NOT NULL DEFAULT 1 COMMENT '累计错误次数',
    `is_mastered`            TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否已掌握：0未掌握，1已掌握',
    `ai_diagnosis`           TEXT DEFAULT NULL COMMENT 'AI错因诊断文本',
    `last_wrong_at`          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '最近出错时间',
    `updated_at`             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_wrong_questions_stu_q` (`student_id`, `question_id`),
    KEY `idx_wrong_questions_stu_course_kp` (`student_id`, `course_id`, `is_mastered`, `knowledge_point_id`),
    KEY `idx_wrong_questions_course` (`course_id`),
    KEY `idx_wrong_questions_kp` (`knowledge_point_id`),
    KEY `idx_wrong_questions_q` (`question_id`),
    CONSTRAINT `fk_wrong_questions_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`user_id`) ON DELETE CASCADE,
    CONSTRAINT `fk_wrong_questions_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_wrong_questions_kp` FOREIGN KEY (`knowledge_point_id`) REFERENCES `knowledge_points` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_wrong_questions_question` FOREIGN KEY (`question_id`) REFERENCES `question_bank` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生错题本表';

-- ============================================================================
-- 五、在线主题讨论域（2 张表）
-- ============================================================================

-- 22. 讨论主题表（discussion_topics）
CREATE TABLE IF NOT EXISTS `discussion_topics` (
    `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主题编号',
    `course_id`   BIGINT UNSIGNED NOT NULL COMMENT '所属课程编号',
    `chapter_id`  BIGINT UNSIGNED DEFAULT NULL COMMENT '关联章节编号（全课讨论可NULL）',
    `author_id`   BIGINT UNSIGNED NOT NULL COMMENT '发帖人编号（师生均可）',
    `title`       VARCHAR(200) NOT NULL COMMENT '主题标题',
    `content`     MEDIUMTEXT NOT NULL COMMENT '主题正文（Markdown）',
    `is_pinned`   TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否置顶：0普通，1置顶',
    `reply_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '回复总数（由触发器维护）',
    `created_at`  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at`  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_discussion_topics_course_pin_time` (`course_id`, `is_pinned`, `created_at`),
    KEY `idx_discussion_topics_chapter` (`chapter_id`),
    KEY `idx_discussion_topics_author` (`author_id`),
    CONSTRAINT `fk_discussion_topics_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_discussion_topics_chapter` FOREIGN KEY (`chapter_id`) REFERENCES `chapters` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_discussion_topics_author` FOREIGN KEY (`author_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='讨论主题表';

-- 23. 讨论回复表（discussion_replies）
CREATE TABLE IF NOT EXISTS `discussion_replies` (
    `id`              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '回复编号',
    `topic_id`        BIGINT UNSIGNED NOT NULL COMMENT '所属主题编号',
    `parent_reply_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '父回复编号（顶层为NULL）',
    `author_id`       BIGINT UNSIGNED NOT NULL COMMENT '回复人编号（师生均可）',
    `content`         TEXT NOT NULL COMMENT '回复正文',
    `created_at`      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at`      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_discussion_replies_topic_time` (`topic_id`, `created_at`),
    KEY `idx_discussion_replies_parent` (`parent_reply_id`),
    KEY `idx_discussion_replies_author` (`author_id`),
    CONSTRAINT `fk_discussion_replies_topic` FOREIGN KEY (`topic_id`) REFERENCES `discussion_topics` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_discussion_replies_parent` FOREIGN KEY (`parent_reply_id`) REFERENCES `discussion_replies` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_discussion_replies_author` FOREIGN KEY (`author_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='讨论回复表';

-- ============================================================================
-- 六、学习笔记与 AI 导学域（3 张表）
-- ============================================================================

-- 24. 个人学习笔记表（study_notes）
CREATE TABLE IF NOT EXISTS `study_notes` (
    `id`                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '笔记编号',
    `student_id`         BIGINT UNSIGNED NOT NULL COMMENT '学生编号',
    `course_id`          BIGINT UNSIGNED NOT NULL COMMENT '所属课程编号',
    `chapter_id`         BIGINT UNSIGNED DEFAULT NULL COMMENT '关联章节编号（可选）',
    `knowledge_point_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '关联知识点编号（可选）',
    `source_type`        ENUM('manual', 'ai_summary', 'ai_qa') NOT NULL DEFAULT 'manual' COMMENT '笔记来源类型',
    `title`              VARCHAR(200) NOT NULL COMMENT '笔记标题',
    `content_md`         MEDIUMTEXT NOT NULL COMMENT '结构化Markdown笔记正文',
    `created_at`         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at`         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_study_notes_stu_course_ch` (`student_id`, `course_id`, `chapter_id`, `updated_at`),
    KEY `idx_study_notes_course` (`course_id`),
    KEY `idx_study_notes_chapter` (`chapter_id`),
    KEY `idx_study_notes_kp` (`knowledge_point_id`),
    CONSTRAINT `fk_study_notes_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`user_id`) ON DELETE CASCADE,
    CONSTRAINT `fk_study_notes_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_study_notes_chapter` FOREIGN KEY (`chapter_id`) REFERENCES `chapters` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_study_notes_kp` FOREIGN KEY (`knowledge_point_id`) REFERENCES `knowledge_points` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='个人学习笔记表';

-- 25. AI导学会话表（ai_chat_sessions）
CREATE TABLE IF NOT EXISTS `ai_chat_sessions` (
    `id`           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '会话编号',
    `user_id`      BIGINT UNSIGNED NOT NULL COMMENT '发起用户编号',
    `course_id`    BIGINT UNSIGNED NOT NULL COMMENT '所属课程编号（按课隔离）',
    `session_type` ENUM('qa', 'summary', 'lesson_prep', 'wrong_diagnosis') NOT NULL DEFAULT 'qa' COMMENT '会话业务类型',
    `title`        VARCHAR(200) NOT NULL COMMENT '会话标题',
    `created_at`   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at`   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    KEY `idx_ai_sessions_user_course_time` (`user_id`, `course_id`, `session_type`, `updated_at`),
    KEY `idx_ai_sessions_course` (`course_id`),
    CONSTRAINT `fk_ai_sessions_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_ai_sessions_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='AI导学会话表';

-- 26. AI导学消息记录表（ai_chat_messages）
CREATE TABLE IF NOT EXISTS `ai_chat_messages` (
    `id`             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '消息编号',
    `session_id`     BIGINT UNSIGNED NOT NULL COMMENT '所属会话编号',
    `role`           ENUM('user', 'assistant', 'system') NOT NULL DEFAULT 'user' COMMENT '消息角色',
    `content`        MEDIUMTEXT NOT NULL COMMENT '消息正文',
    `citations_json` JSON DEFAULT NULL COMMENT '参考资料出处JSON数组',
    `token_usage`    INT UNSIGNED NOT NULL DEFAULT 0 COMMENT 'Token消耗量',
    `created_at`     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    KEY `idx_ai_messages_session_time` (`session_id`, `created_at`),
    CONSTRAINT `fk_ai_messages_session` FOREIGN KEY (`session_id`) REFERENCES `ai_chat_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='AI导学消息记录表';
