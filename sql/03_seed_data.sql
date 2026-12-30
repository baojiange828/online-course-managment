-- ============================================================================
-- 《在线课程管理系统设计与实现》幂等演示种子数据脚本（26 表 3NF 重构版）
-- 文件: 03_seed_data.sql
-- 说明: 使用 INSERT IGNORE + 固定主键保证完全幂等，可安全重复执行
-- 演示账号密码（唯一登录凭证为学号/工号，密码均由 Python bcrypt rounds=12 真实生成）:
--   管理员（8位工号）: 10000001 / Admin@123
--   教师  （8位工号）: 20260001 ~ 20260003 / Teacher@123
--   学生  （6位学号）: 220101 ~ 220106 / Student@123
-- ============================================================================

SET NAMES utf8mb4;
USE `online_course_mgmt`;

-- ============================================================================
-- 1. 专业目录表（majors：3 学科大类 / 4 专业类 / 12 个具体专业）
-- ============================================================================
INSERT IGNORE INTO `majors` (`id`, `discipline`, `major_category`, `name`, `code`, `sort_order`, `is_active`) VALUES
(1,  '工学',   '计算机类',       '计算机科学与技术',     '080901', 1,  1),
(2,  '工学',   '计算机类',       '软件工程',             '080902', 2,  1),
(3,  '工学',   '计算机类',       '网络工程',             '080903', 3,  1),
(4,  '工学',   '计算机类',       '信息安全',             '080904', 4,  1),
(5,  '工学',   '计算机类',       '数据科学与大数据技术', '080910', 5,  1),
(6,  '工学',   '电子信息类',     '人工智能',             '080717', 6,  1),
(7,  '工学',   '电子信息类',     '电子信息工程',         '080701', 7,  1),
(8,  '工学',   '电子信息类',     '通信工程',             '080703', 8,  1),
(9,  '理学',   '数学类',         '信息与计算科学',       '070102', 9,  1),
(10, '理学',   '数学类',         '数学与应用数学',       '070101', 10, 1),
(11, '管理学', '管理科学与工程类', '信息管理与信息系统', '120102', 11, 1),
(12, '管理学', '管理科学与工程类', '大数据管理与应用',   '120108', 12, 1);

-- ============================================================================
-- 2. 行政班级表（classes：覆盖全部 12 个专业，共 27 个预置班级）
-- ============================================================================
INSERT IGNORE INTO `classes` (`id`, `major_id`, `name`, `grade_year`, `is_active`) VALUES
(1,  1,  '计科2201',     2022, 1),
(2,  1,  '计科2202',     2022, 1),
(3,  1,  '计科2301',     2023, 1),
(4,  2,  '软工2201',     2022, 1),
(5,  2,  '软工2202',     2022, 1),
(6,  2,  '软工2301',     2023, 1),
(7,  3,  '网工2201',     2022, 1),
(8,  3,  '网工2301',     2023, 1),
(9,  4,  '信安2201',     2022, 1),
(10, 4,  '信安2301',     2023, 1),
(11, 5,  '数科2201',     2022, 1),
(12, 5,  '数科2202',     2022, 1),
(13, 5,  '数科2301',     2023, 1),
(14, 6,  '人工智能2201', 2022, 1),
(15, 6,  '人工智能2301', 2023, 1),
(16, 7,  '电信2201',     2022, 1),
(17, 7,  '电信2301',     2023, 1),
(18, 8,  '通信2201',     2022, 1),
(19, 8,  '通信2301',     2023, 1),
(20, 9,  '信计2201',     2022, 1),
(21, 9,  '信计2301',     2023, 1),
(22, 10, '应数2201',     2022, 1),
(23, 10, '应数2301',     2023, 1),
(24, 11, '信管2201',     2022, 1),
(25, 11, '信管2301',     2023, 1),
(26, 12, '大数管2201',   2022, 1),
(27, 12, '大数管2301',   2023, 1);

-- ============================================================================
-- 3. 统一账号基础表（users：1 管理员 + 3 教师 + 6 学生）
-- ============================================================================
INSERT IGNORE INTO `users` (
    `id`, `user_code`, `username`, `password_hash`, `real_name`, `role`, `email`, `phone`, `is_active`
) VALUES
(1,  '10000001', '教务管理员', '$2b$12$8FCF7SgSwUx7tqAtFZDel.lacio6XZ.2zf11xyHC.0HaBcGx0In1y', '系统管理员', 'admin',   'admin@course.edu.cn',   '13800000001', 1),
(2,  '20260001', '张老师',     '$2b$12$zrQ.REXbbNBcqmQXZ.UbSewvcMV32K9naqczceT4f310n0iCgqbrq', '张明远',     'teacher', 'zhangmy@course.edu.cn', '13800001001', 1),
(3,  '20260002', '李老师',     '$2b$12$zrQ.REXbbNBcqmQXZ.UbSewvcMV32K9naqczceT4f310n0iCgqbrq', '李静怡',     'teacher', 'lijy@course.edu.cn',    '13800001002', 1),
(4,  '20260003', '王老师',     '$2b$12$zrQ.REXbbNBcqmQXZ.UbSewvcMV32K9naqczceT4f310n0iCgqbrq', '王志强',     'teacher', 'wangzq@course.edu.cn',  '13800001003', 1),
(5,  '220101',   '思远同学',   '$2b$12$wTTRsJOVqAoqH/Una6IBiOmgwK/ugI7SMXejm6mJcf6vGZRwSwAN.', '陈思远',     'student', 'chensy@stu.edu.cn',     '13900002001', 1),
(6,  '220102',   '雨晴同学',   '$2b$12$wTTRsJOVqAoqH/Una6IBiOmgwK/ugI7SMXejm6mJcf6vGZRwSwAN.', '林雨晴',     'student', 'linyq@stu.edu.cn',      '13900002002', 1),
(7,  '220103',   '浩然同学',   '$2b$12$wTTRsJOVqAoqH/Una6IBiOmgwK/ugI7SMXejm6mJcf6vGZRwSwAN.', '周浩然',     'student', 'zhouhr@stu.edu.cn',     '13900002003', 1),
(8,  '220104',   '欣怡同学',   '$2b$12$wTTRsJOVqAoqH/Una6IBiOmgwK/ugI7SMXejm6mJcf6vGZRwSwAN.', '赵欣怡',     'student', 'zhaoxy@stu.edu.cn',     '13900002004', 1),
(9,  '220105',   '宇航同学',   '$2b$12$wTTRsJOVqAoqH/Una6IBiOmgwK/ugI7SMXejm6mJcf6vGZRwSwAN.', '刘宇航',     'student', 'liuyh@stu.edu.cn',      '13900002005', 1),
(10, '220106',   '嘉琪同学',   '$2b$12$wTTRsJOVqAoqH/Una6IBiOmgwK/ugI7SMXejm6mJcf6vGZRwSwAN.', '孙嘉琪',     'student', 'sunjq@stu.edu.cn',      '13900002006', 1);

-- ============================================================================
-- 4. 教师档案表（teachers）与学生档案表（students）
-- ============================================================================
INSERT IGNORE INTO `teachers` (`user_id`, `teacher_no`, `major_id`, `title`, `department`) VALUES
(2, '20260001', 1, '教授',   '计算机科学与技术学院'),
(3, '20260002', 2, '副教授', '软件学院'),
(4, '20260003', 5, '副教授', '数据科学与人工智能学院');

INSERT IGNORE INTO `students` (`user_id`, `student_no`, `class_id`, `enrollment_year`) VALUES
(5,  '220101', 1,  2022), -- 陈思远 -> 计科2201 (计算机科学与技术)
(6,  '220102', 1,  2022), -- 林雨晴 -> 计科2201 (计算机科学与技术)
(7,  '220103', 2,  2022), -- 周浩然 -> 计科2202 (计算机科学与技术)
(8,  '220104', 4,  2022), -- 赵欣怡 -> 软工2201 (软件工程)
(9,  '220105', 4,  2022), -- 刘宇航 -> 软工2201 (软件工程)
(10, '220106', 11, 2022); -- 孙嘉琪 -> 数科2201 (数据科学与大数据技术)

-- ============================================================================
-- 5. 课程信息（6 门课程，含 target_majors / tags / prerequisite_ids 支撑个性化推荐）
-- ============================================================================
INSERT IGNORE INTO `courses` (
    `id`, `course_code`, `title`, `description`, `syllabus_content`,
    `target_majors`, `tags`, `prerequisite_ids`, `credit`, `total_hours`, `status`, `created_by`
) VALUES
(
    1, 'CS101', '数据结构与算法',
    '系统讲授线性表、栈与队列、树与二叉树、图论及经典排序查找算法，夯实程序设计与算法分析能力。',
    '# 数据结构与算法教学大纲\n\n## 课程目标\n掌握常见逻辑与物理数据结构设计、时间复杂度分析及工程应用。\n\n## 周次安排\n- 第1-2周：线性表、栈与队列\n- 第4-6周：树、二叉树与堆\n- 第8-10周：图论与最短路径算法',
    '["计算机科学与技术", "软件工程", "数据科学与大数据技术", "人工智能"]',
    '["数据结构", "算法", "编程基础", "核心必修"]',
    '[]',
    4.0, 64, 'published', 1
),
(
    2, 'CS201', '数据库系统原理',
    '深入学习关系数据模型、SQL 高级查询、规范化设计、事务隔离级别与 B+ 树索引优化。',
    '# 数据库系统原理教学大纲\n\n## 课程目标\n具备关系型数据库建模、SQL 调优与事务并发控制设计能力。\n\n## 周次安排\n- 第1-3周：关系模型与 SQL 语言\n- 第5-7周：事务 ACID 与并发控制\n- 第8-10周：索引机制与执行计划优化',
    '["计算机科学与技术", "软件工程", "数据科学与大数据技术", "信息管理与信息系统"]',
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
    '["计算机科学与技术", "网络工程", "信息安全"]',
    '["操作系统", "进程调度", "内存管理", "底层系统"]',
    '[1]',
    4.0, 64, 'published', 1
),
(
    5, 'DS201', 'Python数据分析与机器学习',
    '基于 NumPy、Pandas 与 Scikit-Learn 开展数据清洗、特征工程、回归分类及模型评估实践。',
    '# Python数据分析与机器学习教学大纲\n\n## 课程目标\n能够独立完成端到端数据探索、建模训练与指标评估。\n\n## 周次安排\n- 第1-3周：NumPy 与 Pandas 数据处理\n- 第4-7周：监督学习与特征工程\n- 第8-10周：模型评估与可视化分析',
    '["数据科学与大数据技术", "人工智能", "计算机科学与技术", "大数据管理与应用"]',
    '["Python", "数据分析", "机器学习", "人工智能"]',
    '[1]',
    3.0, 48, 'published', 1
),
(
    6, 'AI301', '大语言模型应用与RAG工程实践',
    '聚焦 Prompt 工程、结构化输出、文档切块向量化与检索增强生成（RAG）智能应用开发。',
    '# 大语言模型应用与RAG工程实践教学大纲\n\n## 课程目标\n掌握大模型 API 集成、向量检索与 SSE 流式智能助教系统工程落地。\n\n## 周次安排\n- 第1-2周：大模型提示工程与结构化输出\n- 第3-5周：向量检索与 ChromaDB 知识库构建\n- 第6-8周：RAG 溯源引用与智能评阅安全治理',
    '["计算机科学与技术", "软件工程", "数据科学与大数据技术", "人工智能"]',
    '["大语言模型", "RAG", "人工智能", "Python", "全栈开发"]',
    '[2, 5]',
    2.5, 40, 'published', 1
);

-- ============================================================================
-- 6. 多教师授课授权（course_teachers）
-- ============================================================================
INSERT IGNORE INTO `course_teachers` (`id`, `course_id`, `teacher_id`, `is_lead`, `assigned_by`) VALUES
(1,  1, 2, 1, 1),
(2,  1, 3, 0, 1),
(3,  2, 2, 1, 1),
(4,  2, 4, 0, 1),
(5,  3, 3, 1, 1),
(6,  3, 2, 0, 1),
(7,  4, 2, 1, 1),
(8,  5, 4, 1, 1),
(9,  6, 4, 1, 1),
(10, 6, 3, 0, 1);

-- ============================================================================
-- 7. 学生选课授权记录（含 enrolled 已注册 与 pending 待审核）
-- ============================================================================
INSERT IGNORE INTO `course_enrollments` (
    `id`, `course_id`, `student_id`, `status`, `final_score`, `approved_by`, `approved_at`
) VALUES
(1,  1, 5,  'enrolled', NULL, 1, NOW()),
(2,  2, 5,  'enrolled', NULL, 1, NOW()),
(3,  4, 5,  'pending',  NULL, NULL, NULL),
(4,  1, 6,  'enrolled', NULL, 1, NOW()),
(5,  2, 6,  'enrolled', NULL, 1, NOW()),
(6,  4, 6,  'enrolled', NULL, 1, NOW()),
(7,  1, 7,  'enrolled', NULL, 1, NOW()),
(8,  2, 7,  'enrolled', NULL, 1, NOW()),
(9,  5, 7,  'enrolled', NULL, 1, NOW()),
(10, 1, 8,  'enrolled', NULL, 1, NOW()),
(11, 3, 8,  'enrolled', NULL, 1, NOW()),
(12, 6, 8,  'pending',  NULL, NULL, NULL),
(13, 2, 9,  'enrolled', NULL, 1, NOW()),
(14, 3, 9,  'enrolled', NULL, 1, NOW()),
(15, 1, 10, 'enrolled', NULL, 1, NOW()),
(16, 5, 10, 'enrolled', NULL, 1, NOW()),
(17, 6, 10, 'pending',  NULL, NULL, NULL);

-- ============================================================================
-- 8. 多级课程章节树（chapters）
-- ============================================================================
INSERT IGNORE INTO `chapters` (`id`, `course_id`, `parent_id`, `title`, `week_no`, `summary`, `sort_order`) VALUES
(1,  1, NULL, '第1章 线性表与栈队列',         1, '掌握线性表的顺序与链式存储结构及栈队列典型应用。', 1),
(2,  1, 1,    '1.1 顺序表与单链表操作',       1, '对比数组随机访问与链表动态插入删除的时间复杂度。', 1),
(3,  1, 1,    '1.2 栈与队列工程应用',         2, '学习括号匹配、表达式求值与循环队列缓冲区设计。', 2),
(4,  1, NULL, '第2章 树与二叉树',             4, '理解二叉树递归结构、遍历序列还原与哈夫曼编码。', 2),
(5,  1, 4,    '2.1 二叉树遍历与非递归实现',   4, '掌握前中后序递归与基于栈的迭代遍历、层序 BFS。', 1),
(6,  1, NULL, '第3章 图论与最短路径',         8, '掌握邻接表表示、DFS/BFS 与 Dijkstra 最短路径。', 3),
(7,  2, NULL, '第1章 关系模型与SQL语言',      1, '理解关系代数、模式约束与 SQL 复杂联表聚合查询。', 1),
(8,  2, 7,    '1.1 SQL多表连接与视图设计',    2, '精通 INNER/LEFT JOIN、派生表与逻辑视图封装。', 1),
(9,  2, NULL, '第2章 事务与并发控制',         5, '掌握 ACID 特性、隔离级别、MVCC 与死锁检测。', 2),
(10, 2, NULL, '第3章 索引与查询优化',         8, '深入理解 InnoDB B+ 树聚簇索引与联合索引最左前缀。', 3),
(11, 3, NULL, '第1章 需求分析与UML建模',      1, '使用用例图、类图与时序图精确表达软件需求。', 1),
(12, 3, NULL, '第2章 软件体系结构与分层设计', 4, '实践前后端分离、RESTful 契约与三层服务解耦。', 2),
(13, 4, NULL, '第1章 进程管理与调度算法',     1, '学习进程状态机、时间片轮转与多级反馈队列。', 1),
(14, 4, NULL, '第2章 虚拟内存与页面置换',     5, '理解分页分段、缺页中断与 LRU 页面置换策略。', 2),
(15, 5, NULL, '第1章 NumPy与Pandas数据清洗',  1, '掌握向量化计算、缺失值填充与分组透视分析。', 1),
(16, 5, NULL, '第2章 监督学习与回归分类',     4, '学习线性回归、逻辑回归、决策树与交叉验证。', 2),
(17, 6, NULL, '第1章 Prompt工程与结构化输出', 1, '设计可靠系统提示词与 JSON Schema 严格校验。', 1),
(18, 6, NULL, '第2章 向量检索与RAG系统构建',  3, '实践文本切块、Embedding 向量检索与出处溯源。', 2);

-- ============================================================================
-- 9. 知识点（knowledge_points）
-- ============================================================================
INSERT IGNORE INTO `knowledge_points` (`id`, `course_id`, `chapter_id`, `name`, `description`, `difficulty`, `sort_order`) VALUES
(1,  1, 2,  '单链表指针操作与边界处理',     '头插法、尾插法、虚拟头节点与反转链表指针维护。', 'easy',   1),
(2,  1, 3,  '循环队列判空与判满条件',       '少用一个存储单元或维护长度变量区分队空队满。', 'medium', 1),
(3,  1, 5,  '二叉树前中后序与层序遍历',     '递归与显式栈迭代实现及由前序+中序重构二叉树。', 'medium', 1),
(4,  1, 6,  'Dijkstra单源最短路径算法',     '基于优先队列的贪心松弛策略及非负权边前提。', 'hard',   1),
(5,  2, 8,  'SQL多表连接与分组聚合',        'INNER JOIN、LEFT JOIN 过滤位置差异及 GROUP BY 规则。', 'easy',   1),
(6,  2, 9,  '事务隔离级别与MVCC机制',       '脏读、不可重复读、幻读与 InnoDB ReadView 原理。', 'hard',   1),
(7,  2, 10, 'B+树联合索引与最左前缀原则',   '回表查询、覆盖索引及范围查询导致的索引失效分析。', 'medium', 1),
(8,  3, 11, 'UML类图与时序图建模规范',      '关联/聚合/组合关系区分及交互消息生命线表达。', 'easy',   1),
(9,  3, 12, 'RESTful接口契约与分层解耦',    'Router/Service/Model 职责边界与统一错误码设计。', 'medium', 1),
(10, 4, 13, 'CPU进程调度与时间片轮转',      '周转时间、带权周转时间与抢占式调度对比。', 'medium', 1),
(11, 4, 14, 'LRU页面置换与缺页率计算',      'Belady 异常、栈算法特性及近似 LRU 实现。', 'hard',   1),
(12, 5, 15, 'Pandas分组聚合与缺失值处理',   'groupby-agg 管道及均值/中位数/前向填充策略。', 'easy',   1),
(13, 5, 16, '过拟合诊断与交叉验证评估',     '偏差-方差权衡、K 折交叉验证与 F1/ROC 指标。', 'medium', 1),
(14, 6, 17, '大模型JSON结构化输出校验',     '提示词约束与 Pydantic 模式校验防幻觉实践。', 'medium', 1),
(15, 6, 18, 'RAG切片参数与余弦相似度召回',  'chunk_size/overlap 权衡、Top-K 与相似度阈值过滤。', 'hard',   1);

-- ============================================================================
-- 10. 示例教学资源元数据（course_resources，含音视频讲稿 transcript_text）
-- ============================================================================
INSERT IGNORE INTO `course_resources` (
    `id`, `course_id`, `chapter_id`, `knowledge_point_id`, `title`, `resource_type`,
    `file_name`, `file_path`, `file_size`, `mime_type`, `transcript_text`, `vector_status`, `uploaded_by`
) VALUES
(1,  1, 1, NULL, '数据结构与算法课程教学大纲', 'syllabus', 'CS101_syllabus.pdf', 'courses/1/CS101_syllabus.pdf', 245760, 'application/pdf', NULL, 'pending', 2),
(2,  1, 2, 1,    '第1章讲义：顺序表与单链表精讲', 'handout', 'CS101_ch1_linked_list.pdf', 'courses/1/CS101_ch1_linked_list.pdf', 1048576, 'application/pdf', NULL, 'pending', 2),
(3,  1, 3, 2,    '微课视频：栈与循环队列可视化演示', 'video', 'CS101_ch1_stack_queue.mp4', 'courses/1/CS101_ch1_stack_queue.mp4', 18874368, 'video/mp4', '本节讲解栈的后进先出特性与循环队列实现。为区分队空与队满，工程上常采用预留一个空闲单元的方案：队空条件为 front == rear，队满条件为 (rear + 1) % capacity == front。', 'pending', 2),
(4,  1, 5, 3,    '课件：二叉树遍历递归与迭代实现', 'slide', 'CS101_ch2_binary_tree.pptx', 'courses/1/CS101_ch2_binary_tree.pptx', 2097152, 'application/vnd.openxmlformats-officedocument.presentationml.presentation', NULL, 'pending', 3),
(5,  2, 8, 5,    'SQL多表连接与视图设计讲义', 'handout', 'CS201_ch1_sql_join.pdf', 'courses/2/CS201_ch1_sql_join.pdf', 819200, 'application/pdf', NULL, 'pending', 2),
(6,  2, 9, 6,    '课堂录音：事务隔离级别与MVCC深度解析', 'audio', 'CS201_ch2_mvcc.mp3', 'courses/2/CS201_ch2_mvcc.mp3', 6291456, 'audio/mpeg', 'MySQL InnoDB 默认隔离级别为可重复读（REPEATABLE READ）。通过多版本并发控制 MVCC 与 Undo Log 版本链，快照读在不加锁的情况下避免了不可重复读问题，并结合 Next-Key Lock 防止当前读幻读。', 'pending', 2),
(7,  2, 10, 7,   '课件：InnoDB B+树索引与执行计划优化', 'slide', 'CS201_ch3_btree_index.pptx', 'courses/2/CS201_ch3_btree_index.pptx', 1572864, 'application/vnd.openxmlformats-officedocument.presentationml.presentation', NULL, 'pending', 4),
(8,  3, 11, 8,   'UML建模规范与设计文档示例', 'handout', 'SE202_ch1_uml_guide.pdf', 'courses/3/SE202_ch1_uml_guide.pdf', 921600, 'application/pdf', NULL, 'pending', 3),
(9,  5, 15, 12,  'Pandas数据清洗实战手册', 'handout', 'DS201_ch1_pandas_handbook.pdf', 'courses/5/DS201_ch1_pandas_handbook.pdf', 1126400, 'application/pdf', NULL, 'pending', 4),
(10, 6, 18, 15,  'RAG向量检索与知识库隔离实践讲义', 'handout', 'AI301_ch2_rag_architecture.pdf', 'courses/6/AI301_ch2_rag_architecture.pdf', 1310720, 'application/pdf', NULL, 'pending', 4);

-- ============================================================================
-- 11. 学生资源学习进度（student_resource_progress）
-- ============================================================================
INSERT IGNORE INTO `student_resource_progress` (
    `id`, `student_id`, `course_id`, `resource_id`, `is_completed`, `last_position_sec`, `completed_at`
) VALUES
(1,  5,  1, 1, 1, 0,   NOW()),
(2,  5,  1, 2, 1, 0,   NOW()),
(3,  5,  1, 3, 0, 320, NULL),
(4,  5,  2, 5, 1, 0,   NOW()),
(5,  5,  2, 6, 0, 185, NULL),
(6,  6,  1, 1, 1, 0,   NOW()),
(7,  6,  1, 2, 1, 0,   NOW()),
(8,  6,  1, 3, 1, 900, NOW()),
(9,  8,  3, 8, 1, 0,   NOW()),
(10, 10, 5, 9, 1, 0,   NOW());

-- ============================================================================
-- 12. 示例待提交作业（homeworks，便于学生端首页 v_pending_homeworks 即刻展示临期预警）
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

-- ============================================================================
-- 13. 示例题库（question_bank：覆盖单选/多选/判断/简答四类题型）
-- ============================================================================
INSERT IGNORE INTO `question_bank` (
    `id`, `course_id`, `chapter_id`, `knowledge_point_id`, `question_type`,
    `stem`, `options_json`, `answer_json`, `analysis`, `difficulty`, `created_by`
) VALUES
(
    1, 1, 2, 1, 'single_choice',
    '在带头节点的单链表中，原地反转整个链表最优实现的时间复杂度与空间复杂度分别为？',
    '[{"key":"A","text":"O(n), O(n)"},{"key":"B","text":"O(n), O(1)"},{"key":"C","text":"O(log n), O(1)"},{"key":"D","text":"O(n^2), O(1)"}]',
    '"B"',
    '使用三指针 prev/curr/next 单趟迭代反转链表，时间复杂度为 O(n)，额外空间为 O(1)。',
    'easy', 2
),
(
    2, 1, 3, 2, 'multi_choice',
    '关于循环队列（容量为 capacity，队头 front，队尾 rear），以下说法正确的有哪些？',
    '[{"key":"A","text":"预留一个空闲单元时，队满条件为 (rear + 1) % capacity == front"},{"key":"B","text":"使用长度变量 size 记录元素个数可充分利用全部存储单元"},{"key":"C","text":"循环队列在队尾插入元素的时间复杂度为 O(n)"},{"key":"D","text":"队空条件在预留单元方案下为 front == rear"}]',
    '["A","B","D"]',
    '循环队列入队与出队均为 O(1) 操作，C 选项错误。',
    'medium', 2
),
(
    3, 1, 5, 3, 'true_false',
    '仅凭一棵二叉树的前序遍历序列和后序遍历序列，一定可以唯一确定该二叉树的结构。',
    '[{"key":"true","text":"正确"},{"key":"false","text":"错误"}]',
    'false',
    '只有当结合中序遍历（前序+中序 或 后序+中序）时才能唯一重构一般二叉树。',
    'medium', 2
),
(
    4, 1, 6, 4, 'short_answer',
    '简述 Dijkstra 单源最短路径算法的核心贪心思想，并说明为何它不能直接处理含负权边的图。',
    NULL,
    '"每次从未确定最短路径的顶点中选取当前距离起点最近的顶点 u 进行松弛操作。若存在负权边，后续经由其他路径可能使已确定顶点的距离进一步变小，破坏贪心最优子结构前提。"',
    '核心要点：最近未访问点贪心选取 + 边松弛 + 负权边破坏已确定点的最短性假设。',
    'hard', 2
),
(
    5, 2, 8, 5, 'single_choice',
    '在 SQL 中执行 A LEFT JOIN B 时，若希望保留 A 中所有未匹配行并对 B 表的有效状态进行过滤，过滤条件应写在？',
    '[{"key":"A","text":"WHERE 子句"},{"key":"B","text":"ON 连接子句"},{"key":"C","text":"HAVING 子句"},{"key":"D","text":"ORDER BY 子句"}]',
    '"B"',
    '写在 ON 子句在连接匹配阶段过滤 B 表，未匹配行仍以 NULL 保留；写在 WHERE 中会过滤掉 NULL 行退化为内连接。',
    'easy', 2
),
(
    6, 2, 9, 6, 'multi_choice',
    '关于 MySQL InnoDB 事务与 MVCC 机制，以下描述正确的有哪些？',
    '[{"key":"A","text":"InnoDB 默认事务隔离级别为 REPEATABLE READ（可重复读）"},{"key":"B","text":"MVCC 依赖隐藏字段、Undo Log 版本链与 ReadView 实现非阻塞快照读"},{"key":"C","text":"READ UNCOMMITTED 隔离级别可彻底避免脏读"},{"key":"D","text":"Next-Key Lock 结合行锁与间隙锁防止当前读下的幻读"}]',
    '["A","B","D"]',
    'READ UNCOMMITTED 允许读取未提交事务的修改，无法避免脏读。',
    'hard', 2
),
(
    7, 2, 10, 7, 'true_false',
    '对于联合索引 idx(a, b, c)，查询条件 WHERE a = 1 AND c = 3 可以同时走满 a 和 c 两列索引且不发生回表。',
    '[{"key":"true","text":"正确"},{"key":"false","text":"错误"}]',
    'false',
    '根据最左前缀原则，跳过 b 列时 c 列无法直接利用索引有序性进行范围定位（仅可用于索引下推过滤）。',
    'medium', 2
),
(
    8, 2, 9, 6, 'short_answer',
    '简述 InnoDB 中“快照读”与“当前读”的区别，并各举一个典型 SQL 语句示例。',
    NULL,
    '"快照读通过 MVCC 读取历史一致版本且不加锁，如普通 SELECT；当前读读取最新已提交记录并加锁，如 SELECT ... FOR UPDATE、UPDATE、DELETE。"',
    '回答需涵盖加锁行为、版本来源及具体 SQL 示例。',
    'medium', 2
);

-- ============================================================================
-- 14. 示例在线测验与试卷构成（quizzes + quiz_questions）
-- ============================================================================
INSERT IGNORE INTO `quizzes` (
    `id`, `course_id`, `chapter_id`, `title`, `description`,
    `start_at`, `end_at`, `duration_minutes`, `total_score`, `max_attempts`, `status`, `created_by`
) VALUES
(
    1, 1, 1, '阶段测验一：线性表、栈队列与二叉树',
    '覆盖第1-3章核心数据结构与算法分析，包含单选、多选、判断与 1 道简答题。',
    DATE_SUB(NOW(), INTERVAL 3 DAY), DATE_ADD(NOW(), INTERVAL 14 DAY),
    45, 100.00, 2, 'published', 2
),
(
    2, 2, 7, '阶段测验一：SQL查询、事务MVCC与索引优化',
    '考察多表连接语义、InnoDB 隔离级别与联合索引最左前缀原则。',
    DATE_SUB(NOW(), INTERVAL 3 DAY), DATE_ADD(NOW(), INTERVAL 14 DAY),
    45, 100.00, 2, 'published', 2
);

INSERT IGNORE INTO `quiz_questions` (`id`, `quiz_id`, `question_id`, `score`, `sort_order`) VALUES
(1, 1, 1, 25.00, 1),
(2, 1, 2, 25.00, 2),
(3, 1, 3, 20.00, 3),
(4, 1, 4, 30.00, 4),
(5, 2, 5, 25.00, 1),
(6, 2, 6, 25.00, 2),
(7, 2, 7, 20.00, 3),
(8, 2, 8, 30.00, 4);

-- ============================================================================
-- 15. 示例部分学生已提交/已发布作业与测验成绩样本（保留 220101 待提交作业便于演示）
-- ============================================================================
INSERT IGNORE INTO `homework_submissions` (
    `id`, `homework_id`, `student_id`, `content_text`, `extracted_text`,
    `status`, `final_score`, `teacher_comment`, `graded_by`, `submit_count`, `submitted_at`, `published_at`
) VALUES
(
    1, 1, 6,
    '使用三指针 prev/curr/next 迭代完成带头节点链表反转，时间复杂度 O(n)，空间复杂度 O(1)；使用快慢指针检测环路。',
    '使用三指针 prev/curr/next 迭代完成带头节点链表反转，时间复杂度 O(n)，空间复杂度 O(1)；使用快慢指针检测环路。',
    'published', 94.00, '逻辑严谨，边界处理与复杂度分析非常完整！', 2, 1, DATE_SUB(NOW(), INTERVAL 1 DAY), NOW()
),
(
    2, 1, 7,
    '已实现链表反转与环检测代码，复杂度为 O(n)。',
    '已实现链表反转与环检测代码，复杂度为 O(n)。',
    'published', 78.00, '核心逻辑正确，建议补充空链表与单节点边界测试说明。', 2, 1, DATE_SUB(NOW(), INTERVAL 1 DAY), NOW()
),
(
    3, 2, 6,
    'SELECT cls.name, AVG(ce.final_score) ... 过滤条件写在 ON 中保留左表行，写在 WHERE 会过滤掉右表为 NULL 的记录。',
    'SELECT cls.name, AVG(ce.final_score) ... 过滤条件写在 ON 中保留左表行，写在 WHERE 会过滤掉右表为 NULL 的记录。',
    'published', 91.00, 'SQL 聚合语句规范，ON/WHERE 对比准确。', 2, 1, DATE_SUB(NOW(), INTERVAL 1 DAY), NOW()
);

INSERT IGNORE INTO `quiz_attempts` (
    `id`, `quiz_id`, `student_id`, `attempt_no`, `status`,
    `objective_score`, `subjective_score`, `total_score`, `started_at`, `submitted_at`, `graded_by`, `graded_at`
) VALUES
(
    1, 1, 6, 1, 'graded',
    70.00, 26.00, 96.00, DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY), 2, DATE_SUB(NOW(), INTERVAL 1 DAY)
),
(
    2, 1, 7, 1, 'graded',
    45.00, 20.00, 65.00, DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY), 2, DATE_SUB(NOW(), INTERVAL 1 DAY)
),
(
    3, 2, 6, 1, 'graded',
    70.00, 25.00, 95.00, DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY), 2, DATE_SUB(NOW(), INTERVAL 1 DAY)
);

INSERT IGNORE INTO `quiz_answers` (
    `id`, `attempt_id`, `question_id`, `student_answer_json`, `is_correct`, `score`, `teacher_feedback`
) VALUES
(1,  1, 1, '"B"', 1, 25.00, NULL),
(2,  1, 2, '["A","B","D"]', 1, 25.00, NULL),
(3,  1, 3, 'false', 1, 20.00, NULL),
(4,  1, 4, '"每次贪心选择当前最短路径顶点并松弛相邻边，负权边会导致已确定顶点的最短距离被后续更新打破。"', 1, 26.00, '阐述准确清晰。'),
(5,  2, 1, '"B"', 1, 25.00, NULL),
(6,  2, 2, '["A","C"]', 0, 0.00, NULL),
(7,  2, 3, 'false', 1, 20.00, NULL),
(8,  2, 4, '"贪心找最小边，但负权边可能出环。"', 1, 20.00, '基本理解贪心策略，负权边原因需更严谨。'),
(9,  3, 5, '"B"', 1, 25.00, NULL),
(10, 3, 6, '["A","B","D"]', 1, 25.00, NULL),
(11, 3, 7, 'false', 1, 20.00, NULL),
(12, 3, 8, '"快照读不加锁读取 MVCC 历史版本（普通 SELECT）；当前读加锁读取最新提交版本（FOR UPDATE/UPDATE）。"', 1, 25.00, '回答准确。');

UPDATE `course_enrollments` SET `final_score` = 95.20 WHERE `course_id` = 1 AND `student_id` = 6;
UPDATE `course_enrollments` SET `final_score` = 70.20 WHERE `course_id` = 1 AND `student_id` = 7;
UPDATE `course_enrollments` SET `final_score` = 93.40 WHERE `course_id` = 2 AND `student_id` = 6;

-- ============================================================================
-- 16. 示例课程讨论主题与嵌套回复（discussion_topics + discussion_replies）
-- ============================================================================
INSERT IGNORE INTO `discussion_topics` (
    `id`, `course_id`, `chapter_id`, `author_id`, `title`, `content`, `is_pinned`, `reply_count`
) VALUES
(
    1, 1, 2, 2, '【课程答疑置顶】第1章单链表与循环队列常见问题汇总',
    '欢迎各位同学在本帖下方提出实验一单链表反转、快慢指针判环以及循环队列边界条件相关的疑问，老师和助教会定期解答。',
    1, 0
),
(
    2, 1, 3, 5, '循环队列为什么通常要少用一个存储单元？',
    '在看第1章微课视频时有个疑问：如果用 (rear + 1) % capacity == front 判满会浪费一个空间，工程里还有没有不浪费空间的办法？',
    0, 0
),
(
    3, 2, 9, 2, '【精华讨论】InnoDB 可重复读级别下真的完全没有幻读吗？',
    '请结合课堂录音里提到的 MVCC 快照读与 Next-Key Lock 当前读机制，谈谈什么场景下仍可能观察到幻读现象。',
    1, 0
);

INSERT IGNORE INTO `discussion_replies` (
    `id`, `topic_id`, `parent_reply_id`, `author_id`, `content`
) VALUES
(1, 2, NULL, 2, '非常好的问题！如果不希望浪费空间，可以在队列结构体中额外维护一个 size 计数器（size == 0 为空，size == capacity 为满），或者增加一个 tag 标志位记录最近一次操作是入队还是出队。'),
(2, 2, 1,    5, '明白了张老师！维护 size 变量实现起来也很直观，我去修改一下实验代码。'),
(3, 3, NULL, 6, '在纯快照读下 ReadView 复用可以避免幻读；但如果事务中先快照读，随后执行了针对新插入数据的 UPDATE 当前读，就会把新行的 trx_id 改成当前事务导致后续快照读看到新行。');

UPDATE `discussion_topics` t
SET t.`reply_count` = (SELECT COUNT(*) FROM `discussion_replies` r WHERE r.`topic_id` = t.`id`);
