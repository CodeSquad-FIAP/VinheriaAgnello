// A senha é gerada pelo bootstrap; nunca fica no código ou no console.
import jenkins.model.*
import hudson.security.*

def instance = Jenkins.get()
def realm = new HudsonPrivateSecurityRealm(false)
def password = System.getenv('JENKINS_ADMIN_PASSWORD')
if (!password) throw new IllegalStateException('JENKINS_ADMIN_PASSWORD obrigatoria')
realm.createAccount('admin', password)
instance.setSecurityRealm(realm)
def strategy = new FullControlOnceLoggedInAuthorizationStrategy()
strategy.setAllowAnonymousRead(false)
instance.setAuthorizationStrategy(strategy)
instance.save()
println '[init] usuario admin criado'
