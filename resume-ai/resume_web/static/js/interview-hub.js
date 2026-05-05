/**
 * interview-hub.js — 求职护航 Hub 页交互逻辑
 */

// ═══════════════════════════════════════════════
// Demo mode detection
// ═══════════════════════════════════════════════
const isDemoMode = new URLSearchParams(window.location.search).get('mode') === 'demo'
  && !sessionStorage.getItem('token');

if (isDemoMode) {
  document.getElementById('demoBanner').classList.add('active');
  document.querySelector('.resume-context').innerHTML =
    '<span class="dot"></span>示例简历：<strong>张三</strong> · 目标岗位：<strong>Java开发工程师</strong> · 应届生';
  document.querySelector('.header-badge').textContent = '演示模式';
}

// ═══════════════════════════════════════════════
// Mock Data — 6 personalized questions
// ═══════════════════════════════════════════════
const mockQuestions = [
  {
    q: "请做一个简单的自我介绍",
    intent: "考察表达能力、逻辑性和与岗位的匹配度",
    difficulty: "必问",
    difficultyClass: "must",
    hint: "控制在1-2分钟，按「教育背景→技术栈→项目经历→求职动机」结构展开，不要复述简历。你在简历里写了Spring Boot和Redis实战经验，这部分要重点提到。",
    reference: "面试官好，我是张三，XX大学计算机专业应届毕业生。在校期间主要使用Java技术栈，熟练掌握Spring Boot、MyBatis、MySQL和Redis。我独立完成过一个校园招聘平台项目，从需求分析到部署上线全程参与，使用Redis做请求队列优化了简历投递接口，把响应时间从2秒降到200毫秒。我对贵司的XX业务方向非常感兴趣，希望能在这个岗位上继续成长。"
  },
  {
    q: "你在项目中遇到的最大技术挑战是什么？怎么解决的？",
    intent: "深挖项目真实性和解决问题的能力",
    difficulty: "高频",
    difficultyClass: "high",
    hint: "选你简历里校园招聘平台项目讲——Redis并发优化那个亮点。按STAR框架：情境（高峰期简历投递并发压力）→任务（优化投递接口响应）→行动（Redis队列+异步处理）→结果（响应时间降90%）。强调你个人的贡献。",
    reference: "我在做校园招聘平台时，最大的挑战是高峰期简历投递的并发处理。当时投递接口响应时间接近2秒，用户反馈很慢。我分析后发现是同步处理简历解析导致的。我的解决方案是用Redis做请求队列，先把投递请求快速写入队列立即返回，再异步消费队列做简历解析和存储。结果是接口响应时间从2秒降到200毫秒，支撑了500+用户的并发访问。如果现在重做，我会再加上数据库慢查询的索引优化，当时这块经验不足做得还不够好。"
  },
  {
    q: "说说你对Spring框架的理解",
    intent: "考察Java基础知识的扎实程度",
    difficulty: "基础",
    difficultyClass: "base",
    hint: "从IOC、AOP两个核心概念切入，结合你在校园招聘平台项目中的实际使用场景说明，比背定义更有说服力。可以提到Spring Boot的自动配置简化了项目搭建。",
    reference: "Spring的核心是IOC和AOP。IOC就是控制反转，把对象的创建和管理交给Spring容器，我们只需要通过注解声明依赖就行。我在项目里通过@Autowired注入Service和Repository，不用自己new对象。AOP是面向切面编程，我在项目里用AOP做了统一的接口日志记录和异常处理，避免在每个方法里写重复代码。另外Spring Boot的自动配置帮我们省了很多XML配置，起步更快，适合快速搭建项目。"
  },
  {
    q: "MySQL索引的原理是什么？什么情况下索引会失效？",
    intent: "考察数据库基础知识和实际经验",
    difficulty: "基础",
    difficultyClass: "base",
    hint: "先讲B+树结构，再说最左前缀原则和常见的索引失效场景。结合你简历里项目的数据量举例子，说明你确实在实际中使用过索引优化。",
    reference: "MySQL索引底层用的是B+树，数据只存在叶子节点，非叶子节点存索引键，这样树的高度低、IO次数少。索引失效的常见情况有：在索引列上做函数运算或计算、使用LIKE '%xxx'左模糊、违反最左前缀原则、使用OR连接非索引列、隐式类型转换等。我在项目里对简历投递表的投递时间和用户ID建了联合索引，查询某用户的投递记录时性能提升很明显。"
  },
  {
    q: "你为什么选择我们公司？",
    intent: "考察求职动机、对公司的了解程度",
    difficulty: "高频",
    difficultyClass: "high",
    hint: "面试前一定要查公司的主营业务、行业地位、近期动态。不要只说「公司很好」，要说出具体的业务方向和技术挑战，结合自己的职业规划来回答，让面试官觉得你是经过思考的选择而非海投。",
    reference: "我关注贵司主要有三个原因。第一，贵司在XX领域的业务规模和行业地位，对于应届生来说是一个很好的起点。第二，我看到贵司最近在XX方向有一些新的尝试，这个方向技术挑战大，和我的技术栈也比较匹配，我希望能在这样的项目中快速成长。第三，我了解到贵司对新人有比较完善的培养机制，我希望第一份工作能在一个有成长体系的环境里打好基础。"
  },
  {
    q: "你未来的职业规划是什么？",
    intent: "考察稳定性和成长潜力",
    difficulty: "高频",
    difficultyClass: "high",
    hint: "分短期（1年）和中期（3年）说，短期侧重技术沉淀和快速上手，中期侧重业务贡献和技术深度。不要太虚，要让人感觉你有方向但也不脱离现实。",
    reference: "短期一年内，我希望快速融入团队，把Java技术栈的基础打扎实，能独立承担模块级别的开发任务。同时深入学习分布式系统和微服务架构，把工作中用到的中间件原理搞清楚。中期三年内，我希望成为团队在某个技术方向上的骨干，比如高并发或数据存储方向，不仅能把需求做好，还能从技术方案上为团队提供有价值的建议。"
  }
];

// ═══════════════════════════════════════════════
// Hub ⇄ Detail navigation
// ═══════════════════════════════════════════════
function openDetail() {
  document.getElementById('hubGrid').classList.add('hub-hidden');
  document.getElementById('footerNote').classList.add('hub-hidden');
  document.getElementById('detailPanel').classList.add('active');
  document.getElementById('mainHeader').querySelector('h1').textContent = '常见问题与回答策略';
  document.getElementById('mainHeader').querySelector('.subtitle').textContent = '基于你的简历和目标岗位，AI 生成个性化面试问题';
  document.getElementById('mainHeader').querySelector('.header-badge').textContent = '个性化生成';
  renderQuestions();
  document.getElementById('detailPanel').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function closeDetail() {
  document.getElementById('hubGrid').classList.remove('hub-hidden');
  document.getElementById('footerNote').classList.remove('hub-hidden');
  document.getElementById('detailPanel').classList.remove('active');
  document.getElementById('mainHeader').querySelector('h1').textContent = '求职护航';
  document.getElementById('mainHeader').querySelector('.subtitle').textContent = '基于你的简历内容和目标岗位，AI 为你量身定制面试策略，助你拿下心仪 Offer';
  document.getElementById('mainHeader').querySelector('.header-badge').textContent = 'AI 个性化定制';
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

// ═══════════════════════════════════════════════
// Expand / Collapse
// ═══════════════════════════════════════════════
function toggleExpand(sectionId, cardEl) {
  const section = document.getElementById(sectionId);
  const isActive = section.classList.contains('active');

  document.querySelectorAll('.expanded-section').forEach(s => s.classList.remove('active'));

  if (!isActive) {
    section.classList.add('active');
    const hubGrid = document.getElementById('hubGrid');
    section.style.display = 'block';
    hubGrid.after(section);
    section.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }
}

function closeExpand(sectionId) {
  const section = document.getElementById(sectionId);
  section.classList.remove('active');
  setTimeout(() => { section.style.display = ''; }, 350);
  document.querySelector('.container').appendChild(section);
}

// ═══════════════════════════════════════════════
// Accordion (面试中 hand-rolled)
// ═══════════════════════════════════════════════
function toggleAccordion(triggerEl) {
  const item = triggerEl.parentElement;
  item.classList.toggle('open');
}

// ═══════════════════════════════════════════════
// Render Questions + Mock Answer
// ═══════════════════════════════════════════════
function renderQuestions() {
  let html = '';
  mockQuestions.forEach((item, i) => {
    html += `
      <div class="question-card">
        <div class="question-top">
          <span class="question-num">0${i + 1}</span>
          <span class="question-text">${item.q}</span>
          <span class="difficulty-tag ${item.difficultyClass}">${item.difficulty}</span>
        </div>
        <div class="question-meta">
          <div class="meta-item">
            <span class="mi-icon">&#x1F441;</span>
            <span>面试官意图：${item.intent}</span>
          </div>
          <div class="meta-item">
            <span class="mi-icon">&#x1F4A1;</span>
            <span>${item.hint}</span>
          </div>
        </div>
        <div class="mock-section">
          <span class="mock-trigger" onclick="toggleMock(this, ${i})">&#x270F; 模拟作答</span>
          <div class="mock-area" id="mockArea${i}">
            <textarea placeholder="在这里写出你的回答...&#10;&#10;比如：面试官好，我是张三...（写完后点击下方按钮查看参考话术对比）" id="mockInput${i}"></textarea>
            <button class="mock-submit" onclick="submitMock(${i})">&#x2728; 提交并对比参考话术</button>
            <div class="mock-result" id="mockResult${i}">
              <div class="compare-grid">
                <div class="compare-col user">
                  <h4>&#x1F4DD; 你的回答</h4>
                  <p id="userAnswer${i}"></p>
                </div>
                <div class="compare-col ref">
                  <h4>&#x2B50; 参考话术</h4>
                  <p>${item.reference}</p>
                </div>
              </div>
              <div class="self-check">
                <strong>&#x2705; 自我检查清单：</strong>
                <li>你是否提到了核心技术栈（Spring Boot、MySQL、Redis）？</li>
                <li>你是否有具体的项目数据支撑（如响应时间从2秒降到200毫秒）？</li>
                <li>你的回答是否控制在1-2分钟内？</li>
                <li>你是否表达了明确的求职动机？</li>
              </div>
            </div>
          </div>
        </div>
      </div>`;
  });
  document.getElementById('questionsContainer').innerHTML = html;
}

function toggleMock(triggerEl, index) {
  const area = document.getElementById('mockArea' + index);
  const isActive = area.classList.contains('active');
  if (isActive) {
    area.classList.remove('active');
    triggerEl.textContent = '✏ 模拟作答';
  } else {
    area.classList.add('active');
    triggerEl.textContent = '✕ 收起';
    setTimeout(() => { document.getElementById('mockInput' + index).focus(); }, 100);
  }
}

function submitMock(index) {
  const input = document.getElementById('mockInput' + index);
  const answer = input.value.trim();
  if (!answer) {
    input.style.borderColor = 'var(--accent)';
    input.placeholder = '请先输入你的回答再提交！';
    input.focus();
    setTimeout(() => { input.style.borderColor = ''; }, 1500);
    return;
  }
  document.getElementById('userAnswer' + index).textContent = answer;
  const result = document.getElementById('mockResult' + index);
  result.classList.add('active');
  result.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}
