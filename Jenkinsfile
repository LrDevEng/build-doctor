pipeline {
    agent { label 'cpp' }

    options {
        timeout(time: 10, unit: 'MINUTES')
    }

    stages {
        stage('Configure') {
            steps { sh 'cmake --preset ci' }
        }
        stage('Build') {
            steps { sh 'cmake --build --preset ci' }
        }
        stage('Test') {
            steps { sh 'ctest --preset ci --output-junit junit.xml' }
        }
    }

    post {
        always {
            junit testResults: 'build/junit.xml', allowEmptyResults: true
        }
        cleanup {
            deleteDir()   // start every build from an empty workspace
        }
    }
}
