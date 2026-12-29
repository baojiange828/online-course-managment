-- ============================================================================
-- 《在线课程管理系统设计与实现》幂等演示种子数据脚本
-- 文件: 03_seed_data.sql
-- 说明: 使用 INSERT IGNORE + 固定主键保证完全幂等，可安全重复执行
-- 演示账号密码（均由 Python bcrypt rounds=12 真实生成哈希）:
--   管理员: admin / Admin@123
--   教师:   teacher1 ~ teacher3 / Teacher@123
--   学生:   student1 ~ student6 / Student@123
-- ============================================================================

SET NAMES utf8mb4;
USE `online_course_mgmt`;

-- ============================================================================
-- 1. 用户信息（1 管理员 + 3 教师 + 6 学生）
-- ============================================================================
INSERT IGNORE INTO `users` (
    `id`, `username`, `password_hash`, `real_name`, `role`,
    `user_code`, `major`, `class_name`, `email`, `phone`, `is_active`
) VALUES
(1, 'admin',    '$2b$12$8FCF7SgSwUx7tqAtFZDel.lacio6XZ.2zf11xyHC.0HaBcGx0In1y', '系统管理员', 'admin',   'A0001',    NULL,               NULL,       'admin@course.edu.cn',   '13800000001', 1),
(2, 'teacher1', '$2b$12$zrQ.REXbbNBcqmQXZ.UbSewvcMV32K9naqczceT4f310n0iCgqbrq', '张明远',     'teacher', 'T1001',    '计算机科学与技术', NULL,       'zhangmy@course.edu.cn', '13800001001', 1),
(3, 'teacher2', '$2b$12$zrQ.REXbbNBcqmQXZ.UbSewvcMV32K9naqczceT4f310n0iCgqbrq', '李静怡',     'teacher', 'T1002',    '软件工程',         NULL,       'lijy@course.edu.cn',    '13800001002', 1),
(4, 'teacher3', '$2b$12$zrQ.REXbbNBcqmQXZ.UbSewvcMV32K9naqczceT4f310n0iCgqbrq', '王志强',     'teacher', 'T1003',    '数据科学',         NULL,       'wangzq@course.edu.cn',  '13800001003', 1),
(5, 'student1', '$2b$12$wTTRsJOVqAoqH/Una6IBiOmgwK/ugI7SMXejm6mJcf6vGZRwSwAN.', '陈思远',     'student', '20220101', '计算机科学与技术', '计科2201', 'chensy@stu.edu.cn',     '13900002001', 1),
(6, 'student2', '$2b$12$wTTRsJOVqAoqH/Una6IBiOmgwK/ugI7SMXejm6mJcf6vGZRwSwAN.', '林雨晴',     'student', '20220102', '计算机科学与技术', '计科2201', 'linyq@stu.edu.cn',      '13900002002', 1),
(7, 'student3', '$2b$12$wTTRsJOVqAoqH/Una6IBiOmgwK/ugI7SMXejm6mJcf6vGZRwSwAN.', '周浩然',     'student', '20220201', '计算机科学与技术', '计科2202', 'zhouhr@stu.edu.cn',     '13900002003', 1),
(8, 'student4', '$2b$12$wTTRsJOVqAoqH/Una6IBiOmgwK/ugI7SMXejm6mJcf6vGZRwSwAN.', '赵欣怡',     'student', '20220202', '软件工程',         '软工2201', 'zhaoxy@stu.edu.cn',     '13900002004', 1),
(9, 'student5', '$2b$12$wTTRsJOVqAoqH/Una6IBiOmgwK/ugI7SMXejm6mJcf6vGZRwSwAN.', '刘宇航',     'student', '20220301', '软件工程',         '软工2201', 'liuyh@stu.edu.cn',      '13900002005', 1),
(10,'student6', '$2b$12$wTTRsJOVqAoqH/Una6IBiOmgwK/ugI7SMXejm6mJcf6vGZRwSwAN.', '孙嘉琪',     'student', '20220401', '数据科学',         '数科2201', 'sunjq@stu.edu.cn',      '13900002006', 1);

-- ============================================================================
-- 2. 课程信息（6 门课程，含 target_majors / tags / prerequisite_ids 支撑个性化推荐）
-- ============================================================================
INSERT IGNORE INTO `courses` (
    `id`, `course_code`, `title`, `description`, `syllabus_content`,
    `target_majors`, `tags`, `prerequisite_ids`, `credit`, `total_hours`, `status`, `created_by`
) VALUES
(
    1, 'CS101', '数据结构与算法',
    '系统讲授线性表、栈与队列、树与二叉树、图论及经典排序查找算法，夯实程序设计与算法分析能力。',
    '# 数据结构与算法教学大纲\n\n## 课程目标\n掌握常见逻辑与物理数据结构设计、时间复杂度分析及工程应用。\n\n## 周次安排\n- 第1-2周：线性表、栈与队列\n- 第4-6周：树、二叉树与堆\n- 第8-10周：图论与最短路径算法',
    '["计算机科学与技术", "软件工程", "数据科学"]',
    '["数据结构", "算法", "编程基础", "核心必修"]',
    '[]',
    4.0, 64, 'published', 1
),
(
    2, 'CS201', '数据库系统原理',
    '深入学习关系数据模型、SQL 高级查询、规范化设计、事务隔离级别与 B+ 树索引优化。',
    '# 数据库系统原理教学大纲\n\n## 课程目标\n具备关系型数据库建模、SQL 调优与事务并发控制设计能力。\n\n## 周次安排\n- 第1-3周：关系模型与 SQL 语言\n- 第5-7周：事务 ACID 与并发控制\n- 第8-10周：索引机制与执行计划优化',
    '["计算机科学与技术", "软件工程", "数据科学"]',
    '["数据库", "SQL", "事务并发", "后端基础"]',
    '[1]',
    3.5, 56, 'published', 1
),
(
    3, 'SE202', '软件工程与系统设计',
    '面向真实工程实践，覆盖需求规格说明、UML 建模、分层软件体系结构、接口契约与自动化测试。',
    '# 软件工程与系统设计教学大纲\n\n## 课程目标\n掌握软件生命周期工程方法与高质量前后端分离系统设计能力。\n\n## 周次安排\n- 第1-3周：需求分析与 UML 建模\n- 第4-7周：软件体系结构与详细设计\n- 第8-10周：增量交付、测试与部署运维',
    '["软件工程", "计算机科学与技术"]',
    '["软件工程", "UML", "架构设计", "全栈开发"]',
    '[1, 2]',
    3.0, 48, 'published', 1
),
(
    4, 'CS301', '操作系统原理',
    '剖析现代操作系统的进程线程调度、同步互斥、虚拟内存分页与文件系统底层机制。',
    '# 操作系统原理教学大纲\n\n## 课程目标\n理解操作系统核心子系统原理，具备并发问题排查与系统调优能力。\n\n## 周次安排\n- 第1-4周：进程管理与 CPU 调度\n- 第5-8周：虚拟内存与页面置换\n- 第9-12周：文件系统与 I/O 管理',
    '["计算机科学与技术"]',
    '["操作系统", "进程调度", "内存管理", "底层系统"]',
    '[1]',
    4.0, 64, 'published', 1
),
(
    5, 'DS201', 'Python数据分析与机器学习',
    '基于 NumPy、Pandas 与 Scikit-Learn 开展数据清洗、特征工程、回归分类及模型评估实践。',
    '# Python数据分析与机器学习教学大纲\n\n## 课程目标\n能够独立完成端到端数据探索、建模训练与指标评估。\n\n## 周次安排\n- 第1-3周：NumPy 与 Pandas 数据处理\n- 第4-7周：监督学习与特征工程\n- 第8-10周：模型评估与可视化分析',
    '["数据科学", "计算机科学与技术"]',
    '["Python", "数据分析", "机器学习", "人工智能"]',
    '[1]',
    3.0, 48, 'published', 1
),
(
    6, 'AI301', '大语言模型应用与RAG工程实践',
    '聚焦 Prompt 工程、结构化输出、文档切块向量化与检索增强生成（RAG）智能应用开发。',
    '# 大语言模型应用与RAG工程实践教学大纲\n\n## 课程目标\n掌握大模型 API 集成、向量检索与 SSE 流式智能助教系统工程落地。\n\n## 周次安排\n- 第1-2周：大模型提示工程与结构化输出\n- 第3-5周：向量检索与 ChromaDB 知识库构建\n- 第6-8周：RAG 溯源引用与智能评阅安全治理',
    '["计算机科学与技术", "软件工程", "数据科学"]',
    '["大语言模型", "RAG", "人工智能", "Python", "全栈开发"]',
    '[2, 5]',
    2.5, 40, 'published', 1
);

-- ============================================================================
-- 3. 多教师授课授权（course_teachers）
-- ============================================================================
INSERT IGNORE INTO `course_teachers` (`id`, `course_id`, `teacher_id`, `is_lead`, `assigned_by`) VALUES
(1, 1, 2, 1, 1), -- CS101: 张明远(主讲) + 李静怡(协同)
(2, 1, 3, 0, 1),
(3, 2, 2, 1, 1), -- CS201: 张明远(主讲) + 王志强(协同)
(4, 2, 4, 0, 1),
(5, 3, 3, 1, 1), -- SE202: 李静怡(主讲) + 张明远(协同)
(6, 3, 2, 0, 1),
(7, 4, 2, 1, 1), -- CS301: 张明远(主讲)
(8, 5, 4, 1, 1), -- DS201: 王志强(主讲)
(9, 6, 4, 1, 1), -- AI301: 王志强(主讲) + 李静怡(协同)
(10,6, 3, 0, 1);

-- ============================================================================
-- 4. 学生选课授权记录（含 enrolled 已注册 与 pending 待审核）
-- ============================================================================
INSERT IGNORE INTO `course_enrollments` (
    `id`, `course_id`, `student_id`, `status`, `final_score`, `approved_by`, `approved_at`
) VALUES
(1,  1, 5,  'enrolled', NULL, 1, NOW()), -- student1(计科2201): CS101, CS201 (已注册), CS301 (待审核)
(2,  2, 5,  'enrolled', NULL, 1, NOW()),
(3,  4, 5,  'pending',  NULL, NULL, NULL),
(4,  1, 6,  'enrolled', NULL, 1, NOW()), -- student2(计科2201): CS101, CS201, CS301
(5,  2, 6,  'enrolled', NULL, 1, NOW()),
(6,  4, 6,  'enrolled', NULL, 1, NOW()),
(7,  1, 7,  'enrolled', NULL, 1, NOW()), -- student3(计科2202): CS101, CS201, DS201
(8,  2, 7,  'enrolled', NULL, 1, NOW()),
(9,  5, 7,  'enrolled', NULL, 1, NOW()),
(10, 1, 8,  'enrolled', NULL, 1, NOW()), -- student4(软工2201): CS101, SE202 (已注册), AI301 (待审核)
(11, 3, 8,  'enrolled', NULL, 1, NOW()),
(12, 6, 8,  'pending',  NULL, NULL, NULL),
(13, 2, 9,  'enrolled', NULL, 1, NOW()), -- student5(软工2201): CS201, SE202
(14, 3, 9,  'enrolled', NULL, 1, NOW()),
(15, 1, 10, 'enrolled', NULL, 1, NOW()), -- student6(数科2201): CS101, DS201 (已注册), AI301 (待审核)
(16, 5, 10, 'enrolled', NULL, 1, NOW()),
(17, 6, 10, 'pending',  NULL, NULL, NULL);

-- ============================================================================
-- 5. 多级课程章节树（chapters）
-- ============================================================================
INSERT IGNORE INTO `chapters` (`id`, `course_id`, `parent_id`, `title`, `week_no`, `summary`, `sort_order`) VALUES
-- CS101 数据结构与算法
(1,  1, NULL, '第1章 线性表与栈队列',       1, '掌握线性表的顺序与链式存储结构及栈队列典型应用。', 1),
(2,  1, 1,    '1.1 顺序表与单链表操作',     1, '对比数组随机访问与链表动态插入删除的时间复杂度。', 1),
(3,  1, 1,    '1.2 栈与队列工程应用',       2, '学习括号匹配、表达式求值与循环队列缓冲区设计。', 2),
(4,  1, NULL, '第2章 树与二叉树',           4, '理解二叉树递归结构、遍历序列还原与哈夫曼编码。', 2),
(5,  1, 4,    '2.1 二叉树遍历与非递归实现', 4, '掌握前中后序递归与基于栈的迭代遍历、层序 BFS。', 1),
(6,  1, NULL, '第3章 图论与最短路径',       8, '掌握邻接表表示、DFS/BFS 与 Dijkstra 最短路径。', 3),
-- CS201 数据库系统原理
(7,  2, NULL, '第1章 关系模型与SQL语言',    1, '理解关系代数、模式约束与 SQL 复杂联表聚合查询。', 1),
(8,  2, 7,    '1.1 SQL多表连接与视图设计',  2, '精通 INNER/LEFT JOIN、派生表与逻辑视图封装。', 1),
(9,  2, NULL, '第2章 事务与并发控制',       5, '掌握 ACID 特性、隔离级别、MVCC 与死锁检测。', 2),
(10, 2, NULL, '第3章 索引与查询优化',       8, '深入理解 InnoDB B+ 树聚簇索引与联合索引最左前缀。', 3),
-- SE202 软件工程与系统设计
(11, 3, NULL, '第1章 需求分析与UML建模',    1, '使用用例图、类图与时序图精确表达软件需求。', 1),
(12, 3, NULL, '第2章 软件体系结构与分层设计', 4, '实践前后端分离、RESTful 契约与三层服务解耦。', 2),
-- CS301 操作系统原理
(13, 4, NULL, '第1章 进程管理与调度算法',   1, '学习进程状态机、时间片轮转与多级反馈队列。', 1),
(14, 4, NULL, '第2章 虚拟内存与页面置换',   5, '理解分页分段、缺页中断与 LRU 页面置换策略。', 2),
-- DS201 Python数据分析与机器学习
(15, 5, NULL, '第1章 NumPy与Pandas数据清洗', 1, '掌握向量化计算、缺失值填充与分组透视分析。', 1),
(16, 5, NULL, '第2章 监督学习与回归分类',   4, '学习线性回归、逻辑回归、决策树与交叉验证。', 2),
-- AI301 大语言模型应用与RAG工程实践
(17, 6, NULL, '第1章 Prompt工程与结构化输出', 1, '设计可靠系统提示词与 JSON Schema 严格校验。', 1),
(18, 6, NULL, '第2章 向量检索与RAG系统构建', 3, '实践文本切块、Embedding 向量检索与出处溯源。', 2);

-- ============================================================================
-- 6. 知识点（knowledge_points）
-- ============================================================================
INSERT IGNORE INTO `knowledge_points` (`id`, `course_id`, `chapter_id`, `name`, `description`, `difficulty`, `sort_order`) VALUES
(1,  1, 2,  '单链表指针操作与边界处理', '头插法、尾插法、虚拟头节点与反转链表指针维护。', 'easy',   1),
(2,  1, 3,  '循环队列判空与判满条件',   '少用一个存储单元或维护长度变量区分队空队满。', 'medium', 1),
(3,  1, 5,  '二叉树前中后序与层序遍历', '递归与显式栈迭代实现及由前序+中序重构二叉树。', 'medium', 1),
(4,  1, 6,  'Dijkstra单源最短路径算法', '基于优先队列的贪心松弛策略及非负权边前提。', 'hard',   1),
(5,  2, 8,  'SQL多表连接与分组聚合',    'INNER JOIN、LEFT JOIN 过滤位置差异及 GROUP BY 规则。', 'easy',   1),
(6,  2, 9,  '事务隔离级别与MVCC机制',   '脏读、不可重复读、幻读与 InnoDB ReadView 原理。', 'hard',   1),
(7,  2, 10, 'B+树联合索引与最左前缀原则', '回表查询、覆盖索引及范围查询导致的索引失效分析。', 'medium', 1),
(8,  3, 11, 'UML类图与时序图建模规范',  '关联/聚合/组合关系区分及交互消息生命线表达。', 'easy',   1),
(9,  3, 12, 'RESTful接口契约与分层解耦', 'Router/Service/Model 职责边界与统一错误码设计。', 'medium', 1),
(10, 4, 13, 'CPU进程调度与时间片轮转',  '周转时间、带权周转时间与抢占式调度对比。', 'medium', 1),
(11, 4, 14, 'LRU页面置换与缺页率计算',  'Belady 异常、栈算法特性及近似 LRU 实现。', 'hard',   1),
(12, 5, 15, 'Pandas分组聚合与缺失值处理', 'groupby-agg 管道及均值/中位数/前向填充策略。', 'easy',   1),
(13, 5, 16, '过拟合诊断与交叉验证评估', '偏差-方差权衡、K 折交叉验证与 F1/ROC 指标。', 'medium', 1),
(14, 6, 17, '大模型JSON结构化输出校验', '提示词约束与 Pydantic 模式校验防幻觉实践。', 'medium', 1),
(15, 6, 18, 'RAG切片参数与余弦相似度召回', 'chunk_size/overlap 权衡、Top-K 与相似度阈值过滤。', 'hard',   1);

-- ============================================================================
-- 7. 示例教学资源元数据（course_resources，含音视频讲稿 transcript_text）
-- ============================================================================
INSERT IGNORE INTO `course_resources` (
    `id`, `course_id`, `chapter_id`, `knowledge_point_id`, `title`, `resource_type`,
    `file_name`, `file_path`, `file_size`, `mime_type`, `transcript_text`, `vector_status`, `uploaded_by`
) VALUES
(
    1, 1, 1, NULL, '数据结构与算法课程教学大纲', 'syllabus',
    'CS101_syllabus.pdf', 'courses/1/CS101_syllabus.pdf', 245760, 'application/pdf',
    NULL, 'pending', 2
),
(
    2, 1, 2, 1, '第1章讲义：顺序表与单链表精讲', 'handout',
    'CS101_ch1_linked_list.pdf', 'courses/1/CS101_ch1_linked_list.pdf', 1048576, 'application/pdf',
    NULL, 'pending', 2
),
(
    3, 1, 3, 2, '微课视频：栈与循环队列可视化演示', 'video',
    'CS101_ch1_stack_queue.mp4', 'courses/1/CS101_ch1_stack_queue.mp4', 18874368, 'video/mp4',
    '本节讲解栈的后进先出特性与循环队列实现。为区分队空与队满，工程上常采用预留一个空闲单元的方案：队空条件为 front == rear，队满条件为 (rear + 1) % capacity == front。',
    'pending', 2
),
(
    4, 1, 5, 3, '课件：二叉树遍历递归与迭代实现', 'slide',
    'CS101_ch2_binary_tree.pptx', 'courses/1/CS101_ch2_binary_tree.pptx', 2097152, 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    NULL, 'pending', 3
),
(
    5, 2, 8, 5, 'SQL多表连接与视图设计讲义', 'handout',
    'CS201_ch1_sql_join.pdf', 'courses/2/CS201_ch1_sql_join.pdf', 819200, 'application/pdf',
    NULL, 'pending', 2
),
(
    6, 2, 9, 6, '课堂录音：事务隔离级别与MVCC深度解析', 'audio',
    'CS201_ch2_mvcc.mp3', 'courses/2/CS201_ch2_mvcc.mp3', 6291456, 'audio/mpeg',
    'MySQL InnoDB 默认隔离级别为可重复读（REPEATABLE READ）。通过多版本并发控制 MVCC 与 Undo Log 版本链，快照读在不加锁的情况下避免了不可重复读问题，并结合 Next-Key Lock 防止当前读幻读。',
    'pending', 2
),
(
    7, 2, 10, 7, '课件：InnoDB B+树索引与执行计划优化', 'slide',
    'CS201_ch3_btree_index.pptx', 'courses/2/CS201_ch3_btree_index.pptx', 1572864, 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    NULL, 'pending', 4
),
(
    8, 3, 11, 8, 'UML建模规范与设计文档示例', 'handout',
    'SE202_ch1_uml_guide.pdf', 'courses/3/SE202_ch1_uml_guide.pdf', 921600, 'application/pdf',
    NULL, 'pending', 3
),
(
    9, 5, 15, 12, 'Pandas数据清洗实战手册', 'handout',
    'DS201_ch1_pandas_handbook.pdf', 'courses/5/DS201_ch1_pandas_handbook.pdf', 1126400, 'application/pdf',
    NULL, 'pending', 4
),
(
    10, 6, 18, 15, 'RAG向量检索与知识库隔离实践讲义', 'handout',
    'AI301_ch2_rag_architecture.pdf', 'courses/6/AI301_ch2_rag_architecture.pdf', 1310720, 'application/pdf',
    NULL, 'pending', 4
);

-- ============================================================================
-- 8. 学生资源学习进度（student_resource_progress）
-- ============================================================================
INSERT IGNORE INTO `student_resource_progress` (
    `id`, `student_id`, `course_id`, `resource_id`, `is_completed`, `last_position_sec`, `completed_at`
) VALUES
(1, 5, 1, 1, 1, 0,   NOW()), -- student1 在 CS101 已学完 2/4 资源，第3个视频播放至 320 秒
(2, 5, 1, 2, 1, 0,   NOW()),
(3, 5, 1, 3, 0, 320, NULL),
(4, 5, 2, 5, 1, 0,   NOW()), -- student1 在 CS201 已学完 1/3 资源，第6个音频播放至 185 秒
(5, 5, 2, 6, 0, 185, NULL),
(6, 6, 1, 1, 1, 0,   NOW()), -- student2 在 CS101 已学完 3/4 资源
(7, 6, 1, 2, 1, 0,   NOW()),
(8, 6, 1, 3, 1, 900, NOW()),
(9, 8, 3, 8, 1, 0,   NOW()), -- student4 在 SE202 已学完 1/1 资源
(10,10,5, 9, 1, 0,   NOW()); -- student6 在 DS201 已学完 1/1 资源

-- ============================================================================
-- 9. 示例待提交作业（homeworks，便于学生端首页 v_pending_homeworks 即刻展示临期预警）
-- ============================================================================
INSERT IGNORE INTO `homeworks` (
    `id`, `course_id`, `chapter_id`, `knowledge_point_id`, `title`, `description`,
    `reference_answer`, `grading_rubric`, `max_score`, `allow_attachment`, `deadline_at`, `created_by`
) VALUES
(
    1, 1, 2, 1, '实验一：单链表反转与环检测',
    '请实现带头节点单链表的原地反转函数，并使用快慢指针检测链表是否存在环，分析时间与空间复杂度。',
    '使用三指针 prev/curr/next 迭代反转链表（时间 O(n)，空间 O(1)）；快慢指针相遇即存在环。',
    '1. 反转算法正确且无断链（45分）；2. 环检测算法正确（35分）；3. 复杂度分析与边界测试完整（20分）。',
    100.00, 1, DATE_ADD(NOW(), INTERVAL 18 HOUR), 2
),
(
    2, 2, 8, 5, '作业一：复杂 SQL 多表关联与统计视图编写',
    '基于学生选课与成绩关系模式，编写查询各专业班级平均分及及格率的 SQL 语句，并说明 LEFT JOIN 过滤条件放置在 ON 与 WHERE 的语义差异。',
    '将右表筛选条件写在 LEFT JOIN 的 ON 子句可保留左表未匹配行；放在 WHERE 会退化为内连接。',
    '1. SQL 语法与聚合逻辑正确（60分）；2. ON 与 WHERE 语义对比清晰（40分）。',
    100.00, 1, DATE_ADD(NOW(), INTERVAL 5 DAY), 2
);
