-- ============================================================================
-- 《在线课程管理系统设计与实现》视图、存储过程与触发器脚本（26 表 3NF 重构版）
-- 文件: 02_views_procs_triggers.sql
-- 目标数据库: MySQL 8.0+ (online_course_mgmt)
-- 包含: 4 个视图、3 个存储过程、3 个核心触发器 + 2 个配套镜像触发器（共 5 个触发器）
-- 约束: 严禁使用 MySQL 8.0.20+ 废弃的 VALUES() 语法；无 Error 1093 冲突
-- ============================================================================

SET NAMES utf8mb4;
USE `online_course_mgmt`;

-- ============================================================================
-- 一、核心业务视图（4 个）
-- ============================================================================

-- 1. 学生待提交作业总览视图（v_pending_homeworks）
CREATE OR REPLACE VIEW `v_pending_homeworks` AS
SELECT
    ce.student_id AS student_id,
    c.id AS course_id,
    c.title AS course_title,
    h.id AS homework_id,
    h.title AS homework_title,
    h.deadline_at AS deadline_at,
    TIMESTAMPDIFF(SECOND, NOW(), h.deadline_at) AS remaining_seconds,
    CASE WHEN h.deadline_at < NOW() THEN 1 ELSE 0 END AS is_overdue
FROM course_enrollments ce
INNER JOIN courses c
    ON c.id = ce.course_id AND c.status = 'published'
INNER JOIN homeworks h
    ON h.course_id = c.id
LEFT JOIN homework_submissions hs
    ON hs.homework_id = h.id AND hs.student_id = ce.student_id
WHERE ce.status = 'enrolled'
  AND hs.id IS NULL;

-- 2. 学生课程成绩明细视图（v_student_course_scores，关联 students -> classes -> majors）
CREATE OR REPLACE VIEW `v_student_course_scores` AS
SELECT
    ce.student_id AS student_id,
    s.student_no AS user_code,
    u.real_name AS real_name,
    m.name AS major,
    cls.id AS class_id,
    cls.name AS class_name,
    c.id AS course_id,
    c.title AS course_title,
    COALESCE(hw.published_homework_count, 0) AS published_homework_count,
    hw.avg_homework_score AS avg_homework_score,
    COALESCE(qz.graded_quiz_count, 0) AS graded_quiz_count,
    qz.avg_quiz_score AS avg_quiz_score,
    ce.final_score AS final_score
FROM course_enrollments ce
INNER JOIN students s
    ON s.user_id = ce.student_id
INNER JOIN users u
    ON u.id = s.user_id
INNER JOIN classes cls
    ON cls.id = s.class_id
INNER JOIN majors m
    ON m.id = cls.major_id
INNER JOIN courses c
    ON c.id = ce.course_id
LEFT JOIN (
    SELECT
        h.course_id,
        hs.student_id,
        COUNT(hs.id) AS published_homework_count,
        ROUND(AVG(hs.final_score), 2) AS avg_homework_score
    FROM homeworks h
    INNER JOIN homework_submissions hs
        ON hs.homework_id = h.id AND hs.status = 'published'
    GROUP BY h.course_id, hs.student_id
) hw ON hw.course_id = ce.course_id AND hw.student_id = ce.student_id
LEFT JOIN (
    SELECT
        best_q.course_id,
        best_q.student_id,
        COUNT(best_q.quiz_id) AS graded_quiz_count,
        ROUND(AVG(best_q.best_score), 2) AS avg_quiz_score
    FROM (
        SELECT
            q.course_id,
            qa.student_id,
            qa.quiz_id,
            MAX(qa.total_score) AS best_score
        FROM quizzes q
        INNER JOIN quiz_attempts qa
            ON qa.quiz_id = q.id AND qa.status = 'graded'
        GROUP BY q.course_id, qa.student_id, qa.quiz_id
    ) best_q
    GROUP BY best_q.course_id, best_q.student_id
) qz ON qz.course_id = ce.course_id AND qz.student_id = ce.student_id
WHERE ce.status = 'enrolled';

-- 3. 教师班级成绩统计视图（v_class_course_score_stats，关联 students -> classes -> majors）
CREATE OR REPLACE VIEW `v_class_course_score_stats` AS
SELECT
    c.id AS course_id,
    c.title AS course_title,
    m.id AS major_id,
    m.name AS major,
    cls.id AS class_id,
    cls.name AS class_name,
    COUNT(ce.student_id) AS student_count,
    COUNT(ce.final_score) AS graded_count,
    ROUND(AVG(ce.final_score), 2) AS avg_score,
    MAX(ce.final_score) AS max_score,
    MIN(ce.final_score) AS min_score,
    ROUND(
        SUM(CASE WHEN ce.final_score >= 60 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(COUNT(ce.final_score), 0),
        2
    ) AS pass_rate,
    ROUND(
        SUM(CASE WHEN ce.final_score >= 85 THEN 1 ELSE 0 END) * 100.0
        / NULLIF(COUNT(ce.final_score), 0),
        2
    ) AS excellent_rate
FROM course_enrollments ce
INNER JOIN students s
    ON s.user_id = ce.student_id
INNER JOIN classes cls
    ON cls.id = s.class_id
INNER JOIN majors m
    ON m.id = cls.major_id
INNER JOIN courses c
    ON c.id = ce.course_id
WHERE ce.status = 'enrolled'
GROUP BY c.id, c.title, m.id, m.name, cls.id, cls.name;

-- 4. 学生薄弱知识点统计视图（v_student_weak_knowledge_points）
-- 双源融合：测验错题（wrong_questions.is_mastered=0）+ 已发布低分作业（得分率 < 70%）
CREATE OR REPLACE VIEW `v_student_weak_knowledge_points` AS
SELECT
    src.student_id AS student_id,
    src.course_id AS course_id,
    c.title AS course_title,
    ch.id AS chapter_id,
    ch.title AS chapter_title,
    kp.id AS knowledge_point_id,
    kp.name AS knowledge_point_name,
    SUM(src.quiz_wrong_item) AS unmastered_count,
    SUM(src.hw_weak_item) AS weak_homework_count,
    SUM(src.weak_times) AS total_wrong_times,
    MAX(src.event_at) AS latest_wrong_at
FROM (
    SELECT
        wq.student_id,
        wq.course_id,
        wq.knowledge_point_id,
        1 AS quiz_wrong_item,
        0 AS hw_weak_item,
        wq.wrong_count AS weak_times,
        wq.last_wrong_at AS event_at
    FROM wrong_questions wq
    WHERE wq.is_mastered = 0
    UNION ALL
    SELECT
        hs.student_id,
        h.course_id,
        h.knowledge_point_id,
        0 AS quiz_wrong_item,
        1 AS hw_weak_item,
        1 AS weak_times,
        COALESCE(hs.published_at, hs.submitted_at) AS event_at
    FROM homework_submissions hs
    INNER JOIN homeworks h
        ON h.id = hs.homework_id
    WHERE hs.status = 'published'
      AND h.knowledge_point_id IS NOT NULL
      AND h.max_score > 0
      AND (hs.final_score / h.max_score) < 0.70
) src
INNER JOIN knowledge_points kp
    ON kp.id = src.knowledge_point_id
INNER JOIN chapters ch
    ON ch.id = kp.chapter_id
INNER JOIN courses c
    ON c.id = src.course_id
GROUP BY
    src.student_id,
    src.course_id,
    c.title,
    ch.id,
    ch.title,
    kp.id,
    kp.name;

-- ============================================================================
-- 二、核心存储过程（3 个）
-- ============================================================================

DROP PROCEDURE IF EXISTS `sp_batch_enroll_students`;
DROP PROCEDURE IF EXISTS `sp_calc_course_final_score`;
DROP PROCEDURE IF EXISTS `sp_recalc_quiz_attempt_score`;

DELIMITER //

-- 1. 按班级 ID 批量选课授权存储过程（sp_batch_enroll_students）
CREATE PROCEDURE `sp_batch_enroll_students`(
    IN p_course_id BIGINT UNSIGNED,
    IN p_class_id BIGINT UNSIGNED,
    IN p_operator_id BIGINT UNSIGNED,
    OUT p_enrolled_count INT
)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    INSERT INTO course_enrollments (
        course_id, student_id, status, enrolled_at, approved_by, approved_at, updated_at
    )
    SELECT
        p_course_id, s.user_id, 'enrolled', NOW(), p_operator_id, NOW(), NOW()
    FROM students s
    INNER JOIN users u ON u.id = s.user_id
    WHERE u.is_active = 1
      AND s.class_id = p_class_id
    ON DUPLICATE KEY UPDATE
        status = 'enrolled',
        approved_by = p_operator_id,
        approved_at = NOW(),
        updated_at = NOW();

    SELECT COUNT(*) INTO p_enrolled_count
    FROM course_enrollments ce
    INNER JOIN students s ON s.user_id = ce.student_id
    WHERE ce.course_id = p_course_id
      AND ce.status = 'enrolled'
      AND s.class_id = p_class_id;

    COMMIT;
END //

-- 2. 课程综合成绩加权汇总存储过程（sp_calc_course_final_score）
-- 默认权重：作业 0.40 + 测验 0.60；单项缺失自动折算为 100%；直接 JOIN 子查询无 Error 1093
CREATE PROCEDURE `sp_calc_course_final_score`(
    IN p_course_id BIGINT UNSIGNED,
    IN p_homework_weight DECIMAL(4, 2),
    IN p_quiz_weight DECIMAL(4, 2)
)
BEGIN
    DECLARE v_hw_weight DECIMAL(4, 2);
    DECLARE v_qz_weight DECIMAL(4, 2);
    DECLARE v_has_hw TINYINT DEFAULT 0;
    DECLARE v_has_qz TINYINT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    SET v_hw_weight = COALESCE(p_homework_weight, 0.40);
    SET v_qz_weight = COALESCE(p_quiz_weight, 0.60);

    IF v_hw_weight < 0 OR v_qz_weight < 0
       OR (v_hw_weight + v_qz_weight) <> 1.00 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Homework weight and quiz weight must sum to 1.00';
    END IF;

    SELECT EXISTS(
        SELECT 1
        FROM homeworks h
        INNER JOIN homework_submissions hs
            ON hs.homework_id = h.id AND hs.status = 'published'
        WHERE h.course_id = p_course_id
    ) INTO v_has_hw;

    SELECT EXISTS(
        SELECT 1
        FROM quizzes q
        INNER JOIN quiz_attempts qa
            ON qa.quiz_id = q.id AND qa.status = 'graded'
        WHERE q.course_id = p_course_id
    ) INTO v_has_qz;

    IF v_has_hw = 1 AND v_has_qz = 0 THEN
        SET v_hw_weight = 1.00;
        SET v_qz_weight = 0.00;
    ELSEIF v_has_hw = 0 AND v_has_qz = 1 THEN
        SET v_hw_weight = 0.00;
        SET v_qz_weight = 1.00;
    END IF;

    START TRANSACTION;

    UPDATE course_enrollments ce
    LEFT JOIN (
        SELECT
            hs.student_id,
            ROUND(AVG(hs.final_score), 2) AS avg_homework_score
        FROM homeworks h
        INNER JOIN homework_submissions hs
            ON hs.homework_id = h.id AND hs.status = 'published'
        WHERE h.course_id = p_course_id
        GROUP BY hs.student_id
    ) hw ON hw.student_id = ce.student_id
    LEFT JOIN (
        SELECT
            best_q.student_id,
            ROUND(AVG(best_q.best_score), 2) AS avg_quiz_score
        FROM (
            SELECT
                qa.student_id,
                qa.quiz_id,
                MAX(qa.total_score) AS best_score
            FROM quizzes q
            INNER JOIN quiz_attempts qa
                ON qa.quiz_id = q.id AND qa.status = 'graded'
            WHERE q.course_id = p_course_id
            GROUP BY qa.student_id, qa.quiz_id
        ) best_q
        GROUP BY best_q.student_id
    ) qz ON qz.student_id = ce.student_id
    SET ce.final_score = ROUND(
            COALESCE(hw.avg_homework_score, 0) * v_hw_weight
            + COALESCE(qz.avg_quiz_score, 0) * v_qz_weight,
            2
        ),
        ce.updated_at = NOW()
    WHERE ce.course_id = p_course_id
      AND ce.status = 'enrolled';

    COMMIT;
END //

-- 3. 测验作答得分汇总与状态流转存储过程（sp_recalc_quiz_attempt_score）
CREATE PROCEDURE `sp_recalc_quiz_attempt_score`(
    IN p_attempt_id BIGINT UNSIGNED
)
BEGIN
    DECLARE v_obj_score DECIMAL(5, 2) DEFAULT 0.00;
    DECLARE v_subj_score DECIMAL(5, 2) DEFAULT 0.00;
    DECLARE v_pending_subj INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    SELECT
        COALESCE(SUM(CASE
            WHEN qb.question_type IN ('single_choice', 'multi_choice', 'true_false')
            THEN qa.score ELSE 0 END), 0.00),
        COALESCE(SUM(CASE
            WHEN qb.question_type = 'short_answer'
            THEN qa.score ELSE 0 END), 0.00),
        COALESCE(SUM(CASE
            WHEN qb.question_type = 'short_answer' AND qa.is_correct IS NULL
            THEN 1 ELSE 0 END), 0)
    INTO v_obj_score, v_subj_score, v_pending_subj
    FROM quiz_answers qa
    INNER JOIN question_bank qb ON qb.id = qa.question_id
    WHERE qa.attempt_id = p_attempt_id;

    UPDATE quiz_attempts
    SET objective_score = v_obj_score,
        subjective_score = v_subj_score,
        total_score = v_obj_score + v_subj_score,
        status = IF(v_pending_subj = 0, 'graded', 'submitted'),
        graded_at = IF(v_pending_subj = 0, NOW(), graded_at)
    WHERE id = p_attempt_id;

    COMMIT;
END //

DELIMITER ;

-- ============================================================================
-- 三、核心触发器与配套镜像触发器（3 核心 + 2 镜像 = 5 个）
-- ============================================================================

DROP TRIGGER IF EXISTS `trg_quiz_answers_after_insert`;
DROP TRIGGER IF EXISTS `trg_quiz_answers_after_update`;
DROP TRIGGER IF EXISTS `trg_ai_grading_after_update`;
DROP TRIGGER IF EXISTS `trg_discussion_replies_after_insert`;
DROP TRIGGER IF EXISTS `trg_discussion_replies_after_delete`;

DELIMITER //

-- 1a. 测验交卷错题自动沉淀触发器（AFTER INSERT）
CREATE TRIGGER `trg_quiz_answers_after_insert`
AFTER INSERT ON `quiz_answers`
FOR EACH ROW
BEGIN
    DECLARE v_student_id BIGINT UNSIGNED;
    DECLARE v_course_id BIGINT UNSIGNED;
    DECLARE v_kp_id BIGINT UNSIGNED;

    IF NEW.is_correct = 0 THEN
        SELECT student_id INTO v_student_id
        FROM quiz_attempts
        WHERE id = NEW.attempt_id;

        SELECT course_id, knowledge_point_id INTO v_course_id, v_kp_id
        FROM question_bank
        WHERE id = NEW.question_id;

        INSERT INTO wrong_questions (
            student_id, course_id, knowledge_point_id, question_id,
            source_type, last_wrong_answer_json, wrong_count,
            is_mastered, last_wrong_at, updated_at
        )
        VALUES (
            v_student_id, v_course_id, v_kp_id, NEW.question_id,
            'quiz', NEW.student_answer_json, 1,
            0, NOW(), NOW()
        )
        ON DUPLICATE KEY UPDATE
            last_wrong_answer_json = NEW.student_answer_json,
            wrong_count = wrong_count + 1,
            is_mastered = 0,
            last_wrong_at = NOW(),
            updated_at = NOW();
    END IF;
END //

-- 1b. 主观题人工判错错题沉淀镜像触发器（AFTER UPDATE）
CREATE TRIGGER `trg_quiz_answers_after_update`
AFTER UPDATE ON `quiz_answers`
FOR EACH ROW
BEGIN
    DECLARE v_student_id BIGINT UNSIGNED;
    DECLARE v_course_id BIGINT UNSIGNED;
    DECLARE v_kp_id BIGINT UNSIGNED;

    IF NEW.is_correct = 0 AND (OLD.is_correct IS NULL OR OLD.is_correct <> 0) THEN
        SELECT student_id INTO v_student_id
        FROM quiz_attempts
        WHERE id = NEW.attempt_id;

        SELECT course_id, knowledge_point_id INTO v_course_id, v_kp_id
        FROM question_bank
        WHERE id = NEW.question_id;

        INSERT INTO wrong_questions (
            student_id, course_id, knowledge_point_id, question_id,
            source_type, last_wrong_answer_json, wrong_count,
            is_mastered, last_wrong_at, updated_at
        )
        VALUES (
            v_student_id, v_course_id, v_kp_id, NEW.question_id,
            'quiz', NEW.student_answer_json, 1,
            0, NOW(), NOW()
        )
        ON DUPLICATE KEY UPDATE
            last_wrong_answer_json = NEW.student_answer_json,
            wrong_count = wrong_count + 1,
            is_mastered = 0,
            last_wrong_at = NOW(),
            updated_at = NOW();
    END IF;
END //

-- 2. AI智能预评教师复核发布联动触发器（AFTER UPDATE）
CREATE TRIGGER `trg_ai_grading_after_update`
AFTER UPDATE ON `ai_grading_records`
FOR EACH ROW
BEGIN
    IF OLD.review_status = 'pending_review'
       AND NEW.review_status IN ('approved', 'modified') THEN
        UPDATE homework_submissions
        SET final_score = COALESCE(NEW.reviewed_score, NEW.suggested_score),
            teacher_comment = CASE
                WHEN NEW.review_note IS NOT NULL AND NEW.review_note <> ''
                THEN NEW.review_note
                ELSE NEW.suggested_comment
            END,
            graded_by = NEW.reviewed_by,
            status = 'published',
            published_at = NOW(),
            updated_at = NOW()
        WHERE id = NEW.submission_id;
    END IF;
END //

-- 3a. 讨论区回帖计数递增触发器（AFTER INSERT）
CREATE TRIGGER `trg_discussion_replies_after_insert`
AFTER INSERT ON `discussion_replies`
FOR EACH ROW
BEGIN
    UPDATE discussion_topics
    SET reply_count = reply_count + 1,
        updated_at = NOW()
    WHERE id = NEW.topic_id;
END //

-- 3b. 讨论区回帖计数扣减镜像触发器（AFTER DELETE，防 UNSIGNED 下溢）
CREATE TRIGGER `trg_discussion_replies_after_delete`
AFTER DELETE ON `discussion_replies`
FOR EACH ROW
BEGIN
    UPDATE discussion_topics
    SET reply_count = CASE WHEN reply_count > 0 THEN reply_count - 1 ELSE 0 END,
        updated_at = NOW()
    WHERE id = OLD.topic_id;
END //

DELIMITER ;
